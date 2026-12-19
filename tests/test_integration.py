"""Offline tests for the integration helper. No live PVE/PBS commands are run."""
from contextlib import ExitStack, closing, redirect_stdout
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
LOADER = importlib.machinery.SourceFileLoader("host_backup_helper", str(ROOT / "scripts/pbs-host-config-backup"))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
helper = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(helper)

def temporary():
    return tempfile.TemporaryDirectory(prefix=".test-tmp-", dir=ROOT)

def config(**overrides):
    cfg = {"type": "pbs", "namespace": "source-a", "username": "sample@pbs!client",
           "fingerprint": "synthetic-fingerprint", "server": "pbs.example.invalid",
           "datastore": "example-store", "port": 8007}
    cfg.update(overrides)
    return cfg

def fake_stat(mode=stat.S_IFREG | 0o600, uid=0, size=1):
    return SimpleNamespace(st_mode=mode, st_uid=uid, st_size=size)

def fake_credential(metadata=None):
    token = mock.Mock()
    key = mock.Mock()
    token.lstat.return_value = fake_stat()
    key.lstat.return_value = fake_stat()
    key.read_text.return_value = json.dumps(metadata if metadata is not None else {"kdf": "none", "data": "synthetic"})
    return token, key

def create_db(path, rows=2):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE tree (name TEXT)")
        db.executemany("INSERT INTO tree VALUES (?)", [(f"sample-{n}",) for n in range(rows)])
        db.commit()

class InputTests(unittest.TestCase):
    def test_valid_simple_names(self):
        for value in ("example-pbs", "source_a", "A1", "x"):
            with self.subTest(value=value):
                helper.validate_name(value, "storage")
                helper.validate_name(value, "namespace")

    def test_invalid_names(self):
        for value in ("", "../outside", "a/b", "-option", "has space", "a\n", "a.b"):
            with self.subTest(value=value):
                for label in ("storage", "namespace"):
                    with self.assertRaises(RuntimeError):
                        helper.validate_name(value, label)

    def test_valid_storage_config(self):
        with mock.patch.object(helper.subprocess, "check_output", return_value=json.dumps(config()).encode()) as cmd:
            self.assertEqual(helper.read_storage_config("example-pbs", "source-a"), config())
            self.assertEqual(cmd.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_invalid_storage_config(self):
        for change in ({"type": "dir"}, {"disable": 1}, {"namespace": "source-b"},
                       {"username": "sample@pbs"}, {"fingerprint": ""},
                       {"server": None}, {"datastore": ""}, {"port": "invalid"}, {"port": 0}):
            with self.subTest(change=change):
                with mock.patch.object(helper.subprocess, "check_output", return_value=json.dumps(config(**change)).encode()):
                    with self.assertRaises(RuntimeError):
                        helper.read_storage_config("example-pbs", "source-a")

    def test_invalid_json_and_missing_configuration(self):
        for data in (b"not-json", b"[]", b"null", b"{}"):
            with self.subTest(data=data):
                with mock.patch.object(helper.subprocess, "check_output", return_value=data):
                    with self.assertRaises(RuntimeError):
                        helper.read_storage_config("example-pbs", "source-a")
        with mock.patch.object(helper.subprocess, "check_output", side_effect=subprocess.CalledProcessError(2, ["pvesh"])):
            with self.assertRaises(subprocess.CalledProcessError):
                helper.read_storage_config("example-pbs", "source-a")

    def test_valid_credentials(self):
        helper.validate_credentials(*fake_credential())

    def test_missing_credential_or_key(self):
        for index in (0, 1):
            with self.subTest(index=index):
                pair = fake_credential()
                pair[index].lstat.side_effect = FileNotFoundError()
                with self.assertRaisesRegex(RuntimeError, "missing existing"):
                    helper.validate_credentials(*pair)

    def test_credential_file_types_owners_modes_and_sizes(self):
        for invalid in (fake_stat(mode=stat.S_IFLNK | 0o777),
                        fake_stat(mode=stat.S_IFDIR | 0o700),
                        fake_stat(mode=stat.S_IFREG | 0o640),
                        fake_stat(uid=1000), fake_stat(size=0)):
            for index in (0, 1):
                with self.subTest(invalid=invalid, index=index):
                    pair = fake_credential()
                    pair[index].lstat.return_value = invalid
                    with self.assertRaisesRegex(RuntimeError, "root-owned regular"):
                        helper.validate_credentials(*pair)

    def test_key_format_or_interactive_key_rejected(self):
        for metadata in ({"kdf": "scrypt", "data": "synthetic"}, {"kdf": "none"}, [], "synthetic"):
            with self.subTest(metadata=metadata):
                with self.assertRaises(RuntimeError):
                    helper.validate_credentials(*fake_credential(metadata))
        token, key = fake_credential()
        key.read_text.return_value = "malformed"
        with self.assertRaisesRegex(RuntimeError, "invalid PBS encryption key"):
            helper.validate_credentials(token, key)

    def test_requires_administrative_execution(self):
        with mock.patch.object(helper.os, "geteuid", return_value=1000):
            with self.assertRaisesRegex(RuntimeError, "administrative"):
                helper.main(["--storage", "example-pbs", "--namespace", "source-a"])

    def test_native_command_failure_and_noninteractive_stdin(self):
        with mock.patch.object(helper.subprocess, "run", side_effect=subprocess.CalledProcessError(7, ["native-test"])) as cmd:
            with self.assertRaises(subprocess.CalledProcessError):
                helper.run(["native-test"])
            self.assertTrue(cmd.call_args.kwargs["check"])
            self.assertEqual(cmd.call_args.kwargs["stdin"], subprocess.DEVNULL)

class DataTests(unittest.TestCase):
    def test_database_integrity_and_digest(self):
        with temporary() as name:
            path = Path(name) / "config.db"
            create_db(path)
            self.assertEqual(helper.checked_db(path), 2)
            self.assertEqual(helper.digest(path), hashlib.sha256(path.read_bytes()).hexdigest())

    def test_empty_configuration_database(self):
        with temporary() as name:
            path = Path(name) / "config.db"
            create_db(path, rows=0)
            with self.assertRaisesRegex(RuntimeError, "empty"):
                helper.checked_db(path)

    def test_corrupt_database(self):
        with temporary() as name:
            path = Path(name) / "config.db"
            path.write_bytes(b"not a database")
            with self.assertRaises(sqlite3.DatabaseError):
                helper.checked_db(path)

    def test_restored_regular_file(self):
        with temporary() as name:
            root = Path(name)
            (root / "file").write_text("sample")
            self.assertEqual(helper.restored_file(root, Path("file")), root / "file")

    def test_restored_symlink_and_symlink_parent_rejected(self):
        with temporary() as name:
            root = Path(name)
            (root / "real").mkdir()
            (root / "real" / "file").write_text("sample")
            (root / "link").symlink_to(root / "real" / "file")
            (root / "linkdir").symlink_to(root / "real", target_is_directory=True)
            for relative in (Path("link"), Path("linkdir/file"), Path("../outside"), root / "real/file"):
                with self.subTest(relative=relative):
                    with self.assertRaises(RuntimeError):
                        helper.restored_file(root, relative)

    def test_missing_restored_file(self):
        with temporary() as name:
            with self.assertRaisesRegex(RuntimeError, "missing"):
                helper.restored_file(Path(name), Path("absent"))

class MockWorkflowTests(unittest.TestCase):
    def simulate(self, failure=None, verify=True):
        with temporary() as name:
            root = Path(name)
            etc = root / "etc"
            (etc / "network").mkdir(parents=True)
            for filename in ("hostname", "hosts", "fstab", "network/interfaces"):
                (etc / filename).write_text("synthetic " + filename)
            db = root / "source.db"
            create_db(db)
            stage_root = root / "stage"
            stage_root.mkdir()
            calls = []
            metadata = None

            def fake_run(args, **kwargs):
                nonlocal metadata
                calls.append((list(args), kwargs))
                if args[0] != "proxmox-backup-client":
                    kwargs["stdout"].write(b"synthetic inventory\n")
                    return
                if args[1] == "backup":
                    metadata = Path(next(x.split(":", 1)[1] for x in args if x.startswith("pmxcfs.pxar:")))
                    self.assertTrue((metadata / "config.db").is_file())
                    self.assertIn("encrypt", args)
                    self.assertIn("source-a", args)
                    self.assertTrue(kwargs["env"]["PBS_REPOSITORY"].endswith(":example-store"))
                    self.assertNotIn("PBS_PASSWORD", kwargs["env"])
                    if failure == "backup":
                        raise subprocess.CalledProcessError(9, args)
                    return
                destination = Path(args[4])
                if args[3] == "pmxcfs.pxar":
                    destination.mkdir()
                    shutil.copy2(metadata / "config.db", destination / "config.db")
                    if failure == "database":
                        create_bad = destination / "config.db"
                        create_bad.write_bytes(b"damaged")
                elif args[3] == "etc.pxar":
                    shutil.copytree(etc, destination)
                    if failure == "file":
                        (destination / "hosts").write_text("different")
                else:
                    self.fail("unexpected native command")

            out = io.StringIO()
            args = ["--storage", "example-pbs", "--namespace", "source-a"]
            if verify:
                args.append("--verify-restore")
            with ExitStack() as stack:
                stack.enter_context(mock.patch.multiple(helper, ETC_DIR=etc, PMXCFS_DB=db,
                    TEMP_ROOT=stage_root, CREDENTIAL_DIR=root, OPTIONAL_ARCHIVES=()))
                stack.enter_context(mock.patch.object(helper.os, "geteuid", return_value=0))
                stack.enter_context(mock.patch.object(helper.os, "umask"))
                stack.enter_context(mock.patch.object(helper, "read_storage_config", return_value=config()))
                stack.enter_context(mock.patch.object(helper, "validate_credentials"))
                stack.enter_context(mock.patch.object(helper, "run", side_effect=fake_run))
                stack.enter_context(mock.patch.object(helper.time, "time", return_value=1700000000))
                stack.enter_context(mock.patch.dict(helper.os.environ, {"PBS_PASSWORD": "mock-only"}, clear=False))
                stack.enter_context(redirect_stdout(out))
                if failure == "backup":
                    with self.assertRaises(subprocess.CalledProcessError):
                        helper.main(args)
                elif failure in ("file", "database"):
                    with self.assertRaises(RuntimeError):
                        helper.main(args)
                else:
                    helper.main(args)
            self.assertEqual(list(stage_root.iterdir()), [], "temporary working directory leaked")
            native = [x[0][1] for x in calls if x[0][0] == "proxmox-backup-client"]
            return native, out.getvalue()

    def test_mock_backup_and_restore(self):
        native, output = self.simulate()
        self.assertEqual(native, ["backup", "restore", "restore"])
        self.assertIn("BACKUP_OK", output)
        self.assertIn("RESTORE_OK", output)

    def test_mock_backup_only(self):
        native, output = self.simulate(verify=False)
        self.assertEqual(native, ["backup"])
        self.assertNotIn("RESTORE_OK", output)

    def test_failed_backup_cleans_up_and_does_not_restore(self):
        native, output = self.simulate(failure="backup")
        self.assertEqual(native, ["backup"])
        self.assertNotIn("BACKUP_OK", output)

    def test_failed_file_comparison_cleans_up(self):
        native, output = self.simulate(failure="file")
        self.assertEqual(native, ["backup", "restore", "restore"])
        self.assertNotIn("RESTORE_OK", output)

    def test_failed_database_comparison_cleans_up(self):
        native, output = self.simulate(failure="database")
        self.assertEqual(native, ["backup", "restore", "restore"])
        self.assertNotIn("RESTORE_OK", output)

class HookTests(unittest.TestCase):
    def execute_fixture(self, phase, storage=None, returncode=0):
        with temporary() as name:
            root = Path(name)
            fake = root / "fake-service"
            log = root / "calls"
            fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$CALL_LOG"\nexit "$MOCK_EXIT"\n')
            fake.chmod(0o700)
            original = (ROOT / "scripts/pbs-host-config-backup-hook").read_text()
            self.assertEqual(original.count("/usr/bin/systemctl"), 1)
            # Replace only the executable path; never invoke real systemctl.
            fixture = root / "hook"
            fixture.write_text(original.replace("/usr/bin/systemctl", str(fake)))
            env = {"PATH": "/usr/bin:/bin", "CALL_LOG": str(log), "MOCK_EXIT": str(returncode)}
            if storage is not None:
                env["STOREID"] = storage
            proc = subprocess.run(["/bin/sh", str(fixture), phase], env=env, capture_output=True, text=True)
            return proc, log.read_text().splitlines() if log.exists() else []

    def test_other_phases_are_noops(self):
        for phase in ("job-start", "backup-start", "backup-end", "job-abort", ""):
            with self.subTest(phase=phase):
                proc, calls = self.execute_fixture(phase, "example-pbs")
                self.assertEqual(proc.returncode, 0)
                self.assertEqual(calls, [])

    def test_missing_and_wrong_storage_fail_closed(self):
        for storage in (None, "other-storage"):
            with self.subTest(storage=storage):
                proc, calls = self.execute_fixture("job-end", storage)
                self.assertEqual(proc.returncode, 1)
                self.assertIn("unexpected backup storage", proc.stderr)
                self.assertEqual(calls, [])

    def test_job_end_calls_expected_oneshot(self):
        proc, calls = self.execute_fixture("job-end", "example-pbs")
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(calls, ["start", "pbs-host-config-backup@source-a.service"])

    def test_service_failure_propagates(self):
        proc, calls = self.execute_fixture("job-end", "example-pbs", returncode=17)
        self.assertEqual(proc.returncode, 17)
        self.assertEqual(len(calls), 2)

if __name__ == "__main__":
    unittest.main()
