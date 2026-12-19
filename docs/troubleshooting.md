# Troubleshooting

## Missing second-source backup

PVE B has no separate recurring calendar in the two-source design. Its start depends on the native completion webhook. A source error can still emit a matching notification; an aborted or missing job may emit none. A network outage, TLS or permission error, busy destination, or rejected request may prevent B from starting.

1. Establish the expected cycle and eligible guest list, including any exclusions. Check A's native task history and per-guest outcomes. Inspect the host configuration service result and its exact snapshot independently.
2. Check the completion notification and webhook delivery log for the matching scheduled job. On versions using a notification queue, inspect the notification worker journal and pending deliveries as well as the backup task log; a target delivery failure may be recorded separately from the backup task. A successful HTTP response or returned task identifier only indicates request acceptance, not finished backup.
3. On B, inspect native task history and active work for the dedicated trigger identity and expected operation. Compare intended guests with actual task logs and resulting snapshot times in the correct namespace; check their native verification states.
4. If the task is absent, determine whether delivery was never attempted, failed, or returned an uncertain outcome. Resolve the specific network, TLS, token, ACL or lock issue. Do not turn off TLS validation or widen permissions indiscriminately.
5. Before a manual retry, confirm no active or queued relevant task exists, verify whether a late trigger or successful snapshot already covers the operation, and reconcile any partly completed guest backups. Coordinate with the operator and use native PVE backup only for missing coverage. Do not replay an uncertain webhook blindly or rerun A's matching job merely to launch B. A native lock prevents some overlap but not sequential duplicates.
6. Confirm the retry task and exact encrypted snapshots, including verification. Preserve existing valid snapshots.

If independent scheduling is deliberately chosen as a recovery measure, disable the completion matcher before enabling a reviewed independent schedule, and check for in-flight work. Avoid competing triggers. No second scheduler or custom orchestration service is required for the reference design.

## Review each expected cycle

| Observation | Interpretation and next check |
| --- | --- |
| Native task failed | Inspect the task log and per-guest outcomes; preserve successful snapshots. |
| Task absent | Investigate scheduler or trigger delivery; absence is not a reported failure or success. |
| Task OK | Confirm expected backup groups, disk/mount selection, exact snapshots and age. |
| Snapshot not verified or stale | Inspect its verification state and maintenance history; a successful unrelated verification job is insufficient. |
| Notification missing | Inspect native task outcomes, matcher, relay acceptance and mailbox receipt independently. |
| Monitoring unavailable | Use native job history and PBS snapshot/verification listings. |

Maintain an expected schedule and guest inventory. Compare actual recovery-point age with the deployment's recovery objective. Optional external monitoring can help detect absence, but is not part of this design. SMTP failure alerts cannot prove that a missing backup occurred or that every operation succeeded.

## Common issues

| Issue | Checks |
| --- | --- |
| Storage missing or wrong capacity | Verify the physical backing filesystem and persistent mounts at PVE and PBS; check mountpoint identity before writing. Do not create a replacement datastore on the underlying root filesystem. |
| Namespace access or backup owner mismatch | Check the actual PBS storage ID, namespace, user/token ACL intersection and backup group ownership. Use controlled administrative recovery for ownership changes. |
| TLS or authentication error | Verify the expected server identity, trust chain/fingerprint, token scope and protected credentials. Never disable verification. |
| Guest data absent | Inspect VM disk backup flags, CT managed mount flags, bind/device mounts and external data protection. Review [coverage](backup-storage.md#4-backup-coverage). |
| Verification failure | Identify affected snapshots and errors; preserve surviving recovery points, check storage health, investigate the cause and test an isolated recovery with the original key. |
| Capacity not recovered after prune | Prune removes snapshot references; GC later reclaims eligible chunks subject to shared references and native grace conditions. Inspect native task history and filesystem headroom. |
| Host archive missing or failed | Review hook phase and storage identity, oneshot service status, helper exit status, credential permissions, temporary capacity and native PBS task. An aborted guest job may not run the job-end helper. |
| Isolated restore cannot boot or access data | Verify boot/EFI configuration, restored disks, storage mappings and isolation. Do not attach production volumes just to make a test boot. Follow [recovery](recovery.md). |

Use the installed-version native interfaces and inspect the actual task results. Do not delete valid recovery points or alter unrelated infrastructure merely to retry an operation.
