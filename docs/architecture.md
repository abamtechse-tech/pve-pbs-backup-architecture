# 01 - Architecture

## 1. Project Overview

A backup and recovery system built with Proxmox VE (PVE) and Proxmox Backup Server (PBS), relying primarily on native functionality and making use of available infrastructure resources.

The design is intended for individuals, home labs, and small businesses.

## 2. Design Principles

| Principle | Description |
| --- | --- |
| Native First | Prefer the native capabilities of Proxmox VE and PBS. |
| Resource Efficiency | Make use of available infrastructure and reduce unnecessary cost and complexity. |
| Storage Separation | Separate backup storage from system and workload storage. |
| Automation | Automate backup execution and maintenance using the native scheduling and notification mechanisms. |
| Security | Use encryption, scoped identities and permissions, and independently retained recovery keys. |
| Data Integrity | Verify the integrity of stored backups. |
| Recovery First | Establish recoverability through practical restore tests, not backup completion alone. |
| Independence | Keep backup execution independent of SMTP, AI, and external observers. In the two-source design, PVE B depends on delivery and acceptance of the native execution webhook. |

## 3. System Architecture

![PBS Backup system architecture](diagrams/system-architecture.svg)

The logical architecture illustrates two logical Proxmox VE backup sources, without assuming independent physical failure domains. The same core backup and storage design can be used with a single source, without the cross-source completion trigger.

## 4. Component Responsibilities

| Component | Responsibility |
| --- | --- |
| Proxmox VE | Select eligible guests and execute guest backups and restores. |
| VZDump | Back up virtual machines and containers using the native backup mechanism. |
| PBS Client | Back up host configuration through a small custom Python helper, shell hook, and systemd oneshot service. |
| Native Completion Webhook | Request the next source's backup on delivery and acceptance of the matching completion notification. |
| Datastore | Store backup snapshots and their associated data chunks. |
| Namespaces | Separate backup groups and permissions logically by source. |
| Deduplication | Reduce duplicate stored data chunks. |
| Verify New | Verify newly created snapshots independently. |
| Verification | Perform scheduled re-verification of stored snapshots according to verification policy. |
| Prune | Remove eligible snapshot references according to the retention policy. |
| Garbage Collection | Reclaim eligible unreferenced chunks. |
| Dedicated Storage | Provide a persistent filesystem for backup data, separate from workload storage. |
| Native Notifications | Deliver operation results and alerts. |
| ChatGPT Dot | Optional owner-configured analysis of eligible received email, subject to availability and workspace policy. |

## 5. Backup Workflow

1. **Scheduled Backup:** A native recurring backup job starts on the first source.
2. **Guest Backup:** VZDump backs up eligible virtual machines and containers.
3. **Host Configuration:** A synchronous job-end hook submits the host configuration archive using the native PBS client.
4. **Completion Webhook:** A native notification matching the first scheduled job's completion directly triggers the next source's backup, when present, regardless of the completion severity. The next source does not need its own recurring backup schedule. A lost, absent, or rejected webhook can leave that source unprotected for the cycle; check the native tasks and snapshots separately. See [troubleshooting](troubleshooting.md).
5. **PBS Data Management:** PBS stores the encrypted snapshots in the corresponding namespaces. Verify New independently verifies new snapshots as they become available, including host configuration archives.

### Independent maintenance

| Operation | Trigger |
| --- | --- |
| Verify New | New completed snapshots |
| Verification | Native scheduled re-verification |
| Prune | Native scheduled retention policy |
| Garbage Collection | Native scheduled reclamation of eligible unreferenced chunks |

Maintenance uses independent PBS schedules. These schedules are not strict sequential dependencies and do not guarantee that maintenance and backup tasks never overlap.

## 6. Storage Architecture

The design uses dedicated persistent backup storage, separate from system and workload storage. The PBS operating system and its backup datastore are also separated.

The PBS operating system can be included in the guest backup while its datastore and staging disks are excluded, avoiding recursive backup of stored backup data.

A datastore must reside on the intended persistent backup filesystem. No particular server or disk model is required, but available capacity, storage performance, and shared failure domains must be assessed. A separate disk on the same host is not an independent off-site copy.

## 7. Security Architecture

| Function | Mechanism |
| --- | --- |
| Authentication | Dedicated API tokens |
| Authorization | Namespace-scoped ACLs |
| Transport Security | TLS with independently verified server identity |
| Backup Encryption | Native client-side encryption |
| Key Management | Independent recovery key custody |

Each source uses its own scoped backup identity and encryption key. Recovery keys must be retained independently of the encrypted backups and the source infrastructure. Namespaces provide logical separation, not independent physical failure domains. PBS server-side verification of encrypted chunks does not prove that the original plaintext can be decrypted; test restore with independently retained keys. See [security and key custody](security.md).

## 8. Notifications

The public design uses the native notification systems of Proxmox VE and PBS, with authenticated SMTP delivery for warnings, errors, and unknown outcomes. Cloudflare Email Service is the reference relay; another compatible relay can be used.

Where available, a ChatGPT Dot email address may receive notifications for an owner-configured task. SMTP receipt alone does not establish AI analysis or push delivery. Alerts do not control backup execution.

## 9. Architecture Boundaries

| Capability | Validation status |
| --- | --- |
| Guest backups | Tested |
| Backup integrity verification | Tested |
| Guest restore | Tested on selected workloads |
| Host configuration archive recovery | Tested in isolation |
| Container restoration | Not established by the reference tests |
| Independent encryption-key-copy recovery | Not established |
| Complete physical host recovery | Not fully demonstrated |
| Protection against complete site loss | Requires an independent off-site copy |

Local backup protection depends on the survival and accessibility of the backup storage. Local backups are not a replacement for independent off-site copies. See [validation](validation.md) for the distinction between configured, observed, and untested behavior.
