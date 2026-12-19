# Validation and Compatibility

This is a reference architecture, not a certified disaster recovery product. The following separates historical observed results, current configuration, and untested scenarios. No fixed guest count, hardware model, storage capacity or private topology is a design requirement.

## Compatibility

| Component | Reference environment or requirement |
| --- | --- |
| Proxmox VE | 9.2.21 observed on both logical sources |
| Proxmox Backup Server | 4.2.8 running; package 4.2.8-1 installed |
| Host helper | Python 3.11 or later (standard library, including `hashlib.file_digest`) |
| Integration | Native PBS client, PVE CLI, POSIX shell and systemd oneshot service |

Version readback identifies the observed reference environment, not a complete minimum-version or cross-version support matrix. Earlier/later releases and other storage arrangements require their own pilot validation. Consult [PVE](https://github.com/proxmox/pve-docs), [PBS](https://pbs.proxmox.com/docs/), [Python hashlib](https://docs.python.org/3/library/hashlib.html#file-hashing) and [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) for relevant installed-version behavior.

## Historical observed results

| Scenario | Evidence |
| --- | --- |
| Encrypted VM and CT backups | Native tasks and snapshot verification completed successfully |
| Scheduled two-source backup cycle | Successful native tasks on both sources; expected encrypted snapshots checked |
| VM restore to an unused guest ID | Completed; isolated guest booted and root filesystem was readable |
| Tested VM restored to original ID | Native restore, normal boot, service startup and representative application request succeeded without manual repair |
| Guest configuration comparison | All 25 sampled files matched by SHA-256 |
| Host archive restore | Restored pmxcfs database hash, SQLite integrity and nonzero row count matched; four sampled essential configuration files per tested source matched |
| Virtualized PVE system image | Native isolated system-image recovery and Secure Boot succeeded; 12 sampled critical files matched, database integrity passed, and the local API responded |
| SMTP relay | Native target tests on all three sources succeeded with destination receipt confirmed |

The VM generation identifier changed during native restoration; external routing and firewall dependencies remained available, not restored as part of the guest image. The PVE system-image recovery did not restore guest-data disks. Of 49 configuration-tree rows compared by path, type and content digest, 48 matched; the remaining difference was a changing HA runtime-status record. The local API responded and the HTTPS certificate matched; normal CA trust validation failed identically on the original and restored installations during that test. This is not evidence that TLS trust was successfully recovered. A recovered hypervisor attempted guest autostart; the [isolation procedure](recovery.md#recovery-isolation-checklist) addresses that lesson.

## Configured versus observed

The native snapshot backup schedule, separate encrypted storage identities, matching completion trigger, Verify New, verification policy, bounded retention, and independent maintenance calendars were read back. Native backup and verification results have been observed. A native retention dry run was reviewed; the first automatic run under the configured bounded policy and GC under the revised calendar were not observed in the reviewed history. An earlier GC run succeeded.

A documented historical cycle missed the second-source execution when the completion webhook could not reach its destination. A later successful cycle does not make the webhook a guaranteed scheduler. See [troubleshooting](troubleshooting.md).

## Evidence boundaries and further validation

The reference record does not establish container restoration, independent-key-copy-only recovery, complete PBS bootstrap from surviving storage, full bare-metal physical-host recovery, complete virtualized hypervisor guest-data reconstruction, comprehensive application recovery or site-loss recovery. Historical restores used available original keys. Server-side encrypted-chunk verification does not prove plaintext recovery.

SMTP target-test delivery does not establish natural failure-path delivery after every configuration change, AI processing or mobile push delivery. Cloud storage is planned rather than current validated coverage.

## Offline integration tests

From the repository root, run `python3 -B tests/test_integration.py -v`. The standard-library suite uses synthetic SQLite databases, temporary fixtures and mocked native commands. It checks input and credential validation, restore-path safety, failure propagation, cleanup and hook behavior without contacting PVE/PBS or starting a real systemd service. No live access or third-party Python packages are needed.

The public integration helper retains the tested native workflow with narrowly scoped portability and validation improvements. The public copy must be piloted on the intended PVE installation. Local syntax and synthetic/mock checks do not prove live backup, restoration, or native service behavior.
