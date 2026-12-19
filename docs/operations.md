# 03 - Operations

## 1. Automated Backup Workflow

![Automated backup workflow and PBS maintenance](diagrams/operations-workflow.svg)

One native recurring backup job starts the guest backup cycle on Proxmox VE A. At job-end, a synchronous hook submits the host configuration archive using the native PBS client. The native completion notification for the scheduled job triggers the guest backup on Proxmox VE B.

PBS manages verification, retention, and garbage collection independently. The host configuration helper and its hook are custom integration code using the native client. SMTP, AI, and external monitoring are not execution dependencies; the native completion webhook is an execution dependency for source B.

## 2. Scheduling

Use the recurring backup schedule on PVE A as the reference point. Configure the native PBS maintenance calendars relative to this planned start time.

| Operation | Timing | Responsible System |
| --- | --- | --- |
| Guest Backup A | Daily - reference start | PVE A |
| Host Configuration | At job-end | PVE A |
| Guest Backup B | On completion webhook | PVE B |
| Verify New | After each new snapshot | PBS |
| Prune | Daily, reference start + 60 minutes | PBS |
| Verification | Monday-Saturday, reference start + 90 minutes | PBS |
| Garbage Collection | Sunday, reference start + 150 minutes | PBS |

Use a consistent scheduler timezone on PVE A and PBS. The offsets describe native calendar schedules relative to the planned start, not timers that wait for backup completion. Review the calendars when changing the reference schedule. Use an explicit consistent timezone, account for day-boundary rollover and daylight-saving transitions, and verify native next-run values after a change. The weekday choices refer to the maintenance calendar's local day.

## 3. Native Backup Sequencing

Use the native notification system rather than configuring a separate recurring backup schedule on each source.

| Setting | Value |
| --- | --- |
| Notification Type | VZDump |
| Match Job ID | Scheduled backup A |
| Match Mode | All |
| Severity | Any |
| Target | Native HTTPS Webhook |
| Destination | PVE B Backup API |
| Authentication | Dedicated API Token |

PVE B is requested when the completion notification for the matching scheduled job arrives and the destination accepts it, regardless of reported severity. The source guest loop may finish before final task teardown. The matcher requires the scheduled job ID. Upstream documentation specifies that an ordinary manual **Run now** invocation does not include that ID; do not assume it will trigger B. A duplicate matching notification can still request B again.

Use a dedicated scoped API identity for the webhook and independently verified TLS trust. A source error does not necessarily prevent notification; an abort or scheduler outage may produce none. An unreachable or busy destination can reject the request. HTTP acceptance is not backup completion, and the native backup lock does not deduplicate sequential requests. Follow the [missing-backup and retry procedure](troubleshooting.md#missing-second-source-backup) before attempting recovery. Do not add a competing recurring scheduler by default. See the [PVE notification documentation](https://github.com/proxmox/pve-docs/blob/master/notifications.adoc) for event fields and matching semantics.

## 4. Verification

**Verify New** automatically verifies new backup snapshots. **Scheduled Verification** checks stored snapshots that have not been verified or whose verification is outdated.

| Setting | Value |
| --- | --- |
| Verify New | Enabled |
| Ignore Verified | Enabled |
| Outdated After | 30 Days |
| Namespace Depth | 7 |
| Read Threads | 1 |
| Verification Workers | 1 |

The 30-day threshold refers to verification age. Scheduled verification runs six days per week. A successful scheduled job with no eligible snapshots is normal; inspect the exact new snapshot's verification state. For encrypted chunks, server-side verification without the original key checks CRC-32, not the original plaintext digest. See the [PBS technical overview](https://pbs.proxmox.com/docs/technical-overview.html#verification-of-encrypted-chunks) and [recovery validation](validation.md).

## 5. Retention Policy

| Retention Period | Keep |
| --- | ---: |
| Daily | 7 |
| Weekly | 4 |
| Monthly | 2 |

PBS manages retention centrally using its native Prune job across the datastore namespaces. PVE sources retain all snapshots at the source, without separate pruning policies. Native retention rules select snapshots per backup group in order; empty calendar periods do not create snapshots, and counts are not a guarantee of distinct daily, weekly, and monthly dates or a fixed total of 13 snapshots. Review the native dry-run result for the actual groups and protected snapshots before enabling or changing retention. See [PBS maintenance](https://pbs.proxmox.com/docs/maintenance.html).

## 6. Garbage Collection

![Prune and garbage collection](diagrams/retention-and-gc.svg)

Prune removes eligible snapshot references according to the retention policy. Garbage Collection reclaims eligible chunks that are no longer referenced by retained snapshots, subject to native deletion conditions and the grace period. Shared chunks may still be needed by other snapshots; immediate capacity reclamation is not guaranteed.

## 7. Resource Management

| Function | Mechanism |
| --- | --- |
| Backup Execution | Sequential triggering between sources |
| Verification Readers | 1 |
| Verification Workers | 1 |
| Bandwidth Limit | No explicit cap in the reference configuration; choose a measured limit if contention requires it |
| Maintenance Scheduling | Separate native maintenance calendars |
| Storage Management | Native PBS |

The reference schedule distributes maintenance tasks to reduce simultaneous resource usage. Backup execution and maintenance can still overlap when operations take longer than expected. PBS manages its maintenance jobs independently of the cross-source backup sequence. Monitor actual backing filesystem capacity and growth rather than guessing freed bytes from pruned snapshot counts.

## 8. Operational acceptance

The reference backup and verification paths have observed successful native task results. The bounded retention policy was reviewed with a native dry run and configured; the first automatic run under that policy and garbage collection under the revised calendar have not yet been observed in the reviewed evidence. An earlier scheduled GC run completed successfully. See [validation](validation.md) for evidence status. For each cycle, independently check expected guest coverage, the host archive, the destination task, snapshot age and verification status; absence of an alert does not establish success.
