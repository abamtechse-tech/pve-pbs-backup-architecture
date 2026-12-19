# Deployment Guide

This guide focuses on implementing the reference design using an existing Proxmox VE (PVE) and Proxmox Backup Server (PBS) installation. Consult the [PVE documentation source](https://github.com/proxmox/pve-docs) and [PBS documentation](https://pbs.proxmox.com/docs/) for installation and version-specific interface details.

The names `example-pbs`, `source-a`, `source-b`, and `backup-a` are examples. Use the actual node names and a consistent set of identifiers; never copy credentials into example files. See [compatibility](validation.md#compatibility) before installation. Replace them consistently with your own storage, namespace, and job identifiers.

## 1. Separate system and backup storage

See [Backup & Storage](backup-storage.md#1-storage-architecture).

- Prepare a dedicated backup disk with a persistent ext4 mount on PVE. Register the mounted path as Directory storage and enable its mountpoint check (`is_mountpoint`).
- Attach a separate RAW data disk from that storage to the PBS VM. Format only a new, identified empty disk, then mount it persistently inside PBS and create the datastore on that mount.
- Include the PBS OS disk in guest backups (`backup=1`); exclude the datastore disk and any staging disks (`backup=0`).
- Verify both mounts after reboot and check available backing capacity. Configure the PBS mount before services can use the datastore path; confirm the mounted filesystem rather than the underlying root directory. Do not initialize a surviving datastore disk during recovery.

The reference design uses persistent systemd mount units on both PVE and PBS.

## 2. Configure encrypted PBS access

In PBS, create one namespace per source (`source-a` and `source-b`). Create dedicated backup users and API tokens. Assign the PBS `DatastoreBackup` role to the user and token at `/datastore/example-store/source-a` (or `source-b`), where `example-store` is the PBS datastore name, not necessarily the PVE storage ID. Do not grant the backup identity datastore-wide administrative privileges. Use a separate authorized identity for administration, including retention. Confirm effective permissions, group ownership, and namespace access.

In each PVE installation, add a PBS storage definition (for example `example-pbs`) with its own namespace, authorized token, and independently verified PBS TLS fingerprint. Enable native client-side encryption and retain each original recovery key independently of the source and datastore. Label it by source, namespace, storage ID, and key fingerprint; retain historical keys while snapshots depend on them. See [security](security.md). Verify access to the intended namespace and that unrelated namespaces are not accessible.

## 3. Protect guests and the PVE system

Configure the native PVE backup job on source A with the following reference values:

| Setting | Example |
| --- | --- |
| Job ID | backup-a |
| Storage | example-pbs |
| Mode | Snapshot |
| Selection | All eligible guests, with explicit exclusions |
| Source retention | Keep All |
| Repeat missed jobs | Disabled |
| Notification mode | Native notification system |
| Bandwidth | No explicit limit (adjust to available resources) |

Keep the recurring job disabled until pilot backup and restore checks are complete. Review every VM disk and CT mount against the [coverage table](backup-storage.md#4-backup-coverage); do not assume all mounted or external data is included. Snapshot mode is not a universal application-consistency guarantee.

Use the host-configuration helper below for source A. Where a PVE installation is virtualized and has independently bootable system storage, protect its system disk, EFI variables, and VM configuration with native VM backup. Exclude its separate guest-data disks only when those workloads have their own backup coverage. Verify the isolated system-image restore before relying on this alternative.

## 4. Attach the host-configuration helper

The included [Python helper](../scripts/pbs-host-config-backup) is custom integration code. It uses the existing native PBS storage identity, token file, configured TLS fingerprint and noninteractive encryption key. It captures a consistent SQLite online copy of the pmxcfs configuration database, package/system inventory and host configuration archives, then calls `proxmox-backup-client`. It does not implement a backup engine.

The helper requires local administrative execution on PVE, Python 3.11 or later with the standard library, native `pvesh`, `proxmox-backup-client`, `dpkg-query`, `pveversion` and `lsblk`, an existing encrypted PBS storage definition, and nonempty root-owned regular token and key files with no group/other permissions. The helper deliberately supports one top-level namespace per host: storage and namespace names must start with an ASCII alphanumeric and contain only ASCII alphanumerics, hyphens and underscores; root and nested namespaces are not supported by this helper. Use a distinct namespace per host. The helper requires an existing noninteractive key file and does not create or rotate keys.

The temporary staging directory is under `/run`; size it for the SQLite copy and inventory plus the restored database and `/etc` archive when `--verify-restore` is used. It is removed on normal completion or handled failure, but an abrupt kill may leave temporary data; inspect and remove only the known inactive directory. The host archive contains sensitive configuration, including local administrative files and root SSH files if present; keep it encrypted, restrict access and store recovery keys separately. Native logs may include operational metadata. The online SQLite capture is consistent for the database, not for all files simultaneously.

Included files:

| File | Purpose |
| --- | --- |
| [pbs-host-config-backup](../scripts/pbs-host-config-backup) | Native host archive and optional isolated restore check |
| [pbs-host-config-backup-hook](../scripts/pbs-host-config-backup-hook) | Synchronous VZDump job-end trigger |
| [pbs-host-config-backup@.service](../configs/examples/pbs-host-config-backup@.service) | systemd oneshot service |

Review the files before installation. Adapt the storage identifier in the hook and service and the namespace instance in the hook. On the intended PVE host, install the two scripts as root-owned executable files in `/usr/local/sbin/` with mode 0700, and the service template in `/etc/systemd/system/` with mode 0644. Reload systemd.

Before attaching the hook, run the helper with a selected pilot namespace and restore check, for example:

```sh
/usr/local/sbin/pbs-host-config-backup --storage example-pbs --namespace source-a --verify-restore
```

Check the native task, resulting encrypted host snapshot, restored database integrity and file comparisons. The optional restore check compares a sampled set of regular files and rejects symlinks in recovered validation paths; concurrent configuration changes can cause a legitimate mismatch. Adjust the service timeout to measured runtime if necessary. Do not invoke the helper concurrently for the same host and namespace. Review [recovery coverage and limitations](recovery.md).

Set the scheduled job's VZDump script to `/usr/local/sbin/pbs-host-config-backup-hook`. The hook acts only on `job-end`, fails explicitly on a missing or unexpected storage identity, and starts the oneshot service synchronously. A `job-abort` phase does not run the helper; do not assume an aborted job produces the host archive or completion notification. Inspect the service result and snapshot separately. Do not enable a second recurring host-configuration timer for the same source.

## 5. Connect the two native backup jobs

For a single-source deployment, omit this step.

On source B, create a dedicated user and privilege-separated API token for the backup trigger. The trigger token is distinct from the PBS storage identity. Assign a custom role containing only `VM.Backup` and `Datastore.AllocateSpace` to the user and token at the intended guest and storage paths. Example ACLs for automatic selection of all eligible guests:

| PVE ACL path | Effective privilege needed | Applies to |
| --- | --- | --- |
| `/vms` (propagate) | `VM.Backup` | Trigger user and token |
| `/storage/example-pbs` | `Datastore.AllocateSpace` | Trigger user and token |

Use a narrower guest scope and explicit selection when all guests are not intended. Confirm effective permissions; privilege-separated tokens cannot exceed the user's permissions. See [PVE user management](https://github.com/proxmox/pve-docs/blob/master/pveum.adoc).

On source A, create a native HTTPS Webhook notification target that sends a POST request to source B's native VZDump API:

```text
https://pve-b.example.invalid:8006/api2/json/nodes/NODE/vzdump
```

Use the actual node name. Configure method `POST` and the following headers through the native webhook UI. Store the complete API token authorization value in a native protected secret named `auth`; the placeholder below is illustrative, never a real credential.

| Setting | Example |
| --- | --- |
| Content-Type | `application/json` |
| Authorization | `{{ secrets.auth }}` |
| Protected secret `auth` | `PVEAPIToken=USER@REALM!TOKEN_ID=TOKEN_SECRET` (replace placeholders locally) |

Keep certificate validation enabled and establish trust in the destination certificate through the operating system trust store. The reference request body is:

```json
{
  "all": 1,
  "storage": "example-pbs",
  "mode": "snapshot",
  "remove": 0,
  "notification-mode": "notification-system",
  "lockwait": 0
}
```

Configure the plain JSON in the native target UI; the underlying API may encode header and body fields. Do not hand-edit private notification files. Preserve the destination storage's `Keep All` policy. Review guest eligibility: if exclusions or a narrower selection are required, use the installed API's supported selection fields and validate effective permissions. Do not send source A's local hook. `lockwait=0` prevents waiting for an existing backup lock; it is not duplicate detection. Confirm the installed VZDump API schema before applying the example.

Create a native notification matcher with both exact conditions (`type=vzdump` and the actual scheduled `job-id`, illustrated as `backup-a`). Use all-fields matching or the equivalent expression in the installed UI. The ordinary manual Run now action is not a substitute for testing the scheduled job ID. See the [native matcher and webhook reference](https://github.com/proxmox/pve-docs/blob/master/notifications.adoc). Do not add a severity filter. Select the webhook target and verify that unrelated jobs do not match. The target's test action can send a real request and start a backup; use an isolated or explicitly scoped pilot configuration, not the full production payload, for initial testing. After acceptance, confirm source B's native VZDump task, completion result and expected encrypted PBS snapshots. HTTP acceptance or an asynchronous task identifier alone is not proof of completion.

Enable only one recurring guest-backup trigger on source A. Source B receives its start request from the matching completion notification, not from a separate recurring calendar job. Review the actual task results on both sources: a webhook is not a guaranteed exactly-once scheduler. Missing or rejected delivery must be investigated before a controlled retry; see [troubleshooting](troubleshooting.md#missing-second-source-backup).

## 6. Configure PBS maintenance

Use the recurring backup's planned start as the reference. Derive local native maintenance calendars using a consistent explicit timezone. Check weekday rollover, daylight-saving transitions, and next-run readback; avoid ambiguous or skipped local calendar times.

| Native PBS function | Reference configuration |
| --- | --- |
| Verify New | Enabled |
| Prune | Daily, reference start + 60 minutes |
| Retention | 7 daily, 4 weekly, 2 monthly |
| Scheduled verification | Monday-Saturday, reference start + 90 minutes |
| Verification policy | Ignore already verified snapshots; reverify after 30 days |
| Namespace scope | Required namespaces, max depth 7 in the reference design |
| Verification concurrency | One reader and one worker initially |
| Garbage Collection | Sunday, reference start + 150 minutes |

Review the retention policy with a native prune dry run before enabling it. Check capacity, expected backup groups, protected snapshots, and task history. Review each group's actual retention selection rather than assuming a fixed number of snapshots. Verify the first scheduled maintenance outcomes after activation. These are native calendar schedules, not enforced dependencies; longer backup operations may overlap maintenance. Adjust the calendars and resources to the deployment.

See [Operations](operations.md) for the workflow.

## 7. Configure notifications

On PVE A, PVE B and PBS, create native authenticated SMTP targets. The reference deployment uses Cloudflare SMTP Relay. Configure the actual relay server, supported secure transport, authorized sender and recipient using the relay's settings; do not place credentials in the repository.

Create notification matchers for warning, error, and unknown outcomes. Send a native target test from each source and confirm actual mailbox receipt. An eligible ChatGPT Dot email workflow is optional; the owner must configure or authorize analysis, and direct sender availability varies by account/workspace. Verify receipt and intended processing separately.

See [Monitoring & Notifications](monitoring.md).

## 8. Validate and activate

Before enabling the recurring backup:

- Complete a small encrypted backup in each intended namespace and verify the resulting snapshot in PBS.
- Restore a representative VM to an isolated unused guest ID, then check boot, configuration, and application connectivity.
- Test the host-configuration archive and, where used, the isolated system-image recovery.
- Confirm the original encryption keys are available from independent protected custody, compare their fingerprints or file hashes, and perform an isolated recovery using those independently held copies.
- Verify the native webhook and SMTP delivery paths, then enable the daily job and inspect the first completed backup cycle and maintenance task results.

Use [Recovery](recovery.md) for the recovery methods and [Validation](validation.md) for the reference evidence. Before relying on the deployment, establish a PBS bootstrap route that does not require the unavailable PBS instance. A successful local restore does not replace independent backup copies for loss of the complete host or site.
