# 02 - Backup & Storage

## 1. Storage Architecture

The reference implementation uses a dedicated physical backup disk, separate from the disk that holds the Proxmox VE operating system, workloads, and PBS operating system. This is a storage separation pattern, not a guarantee of independent host, controller, power, or site failure domains. PBS runs as a virtual machine with separate system and data disks.

![Storage architecture](diagrams/storage-architecture.svg)

The backup disk is registered as PVE Directory storage. A RAW virtual data disk on that storage provides the persistent ext4 filesystem for the PBS datastore.

| Component | Configuration used |
| --- | --- |
| Backup Disk | Dedicated physical disk |
| PVE Storage Type | Directory |
| Virtual Data Disk | RAW |
| Filesystem | ext4 |
| Persistent Mount | systemd mount units on PVE and PBS |
| PBS OS Disk | `backup=1` |
| PBS Data Disk | `backup=0` |

The PBS operating system is included in guest backups, while the datastore disk is excluded. No particular disk model or capacity is required.

## 2. Datastore & Namespaces

A central PBS datastore separates backup sources through independent namespaces.

![Datastore and namespaces](diagrams/datastore-namespaces.svg)

Each source uses a dedicated backup identity, namespace-scoped permissions, and a separate client-side encryption key. Separate namespaces allow backup groups with identical guest IDs to coexist without conflicts. Each source's dedicated token is scoped to its namespace; ownership still governs access to backup groups. Separate encryption keys can reduce deduplication across sources.

## 3. Native Backup Configuration

| Setting | Value |
| --- | --- |
| Backup Engine | Native VZDump |
| Backup Mode | Snapshot |
| Guest Selection | All eligible guests |
| Client-side Encryption | Enabled |
| Backup Destination | PBS |
| Source Retention | Keep All |
| Retention Management | PBS |
| Repeat Missed Jobs | Disabled for the recurring job |
| Backup Exclusions | Explicit selection |

Eligible new guests are automatically selected, subject to permissions, supported storage, exclusions, and task success. Selection of a guest is not proof that every attached disk or mounted filesystem was backed up. Retention is managed centrally by PBS rather than by individual sources.

## 4. Backup Coverage

| Content | Protection |
| --- | --- |
| Virtual Machines | Native guest backup |
| Containers | Native guest backup |
| PBS Operating System | Native guest backup |
| PVE System and Configuration | Host configuration archives or native VM system image, as applicable |
| PBS Datastore and Staging Disks | Excluded |
| Redundant Data Disks | Excluded where independently protected |

The backup selection includes eligible guests and disks according to the configured exclusions. Backup data must not be recursively included in the backup of PBS itself.

| Guest data | Native coverage to review |
| --- | --- |
| VM system and additional managed disks | Include disks selected for backup; a disk with backup disabled is excluded. |
| Container root filesystem | Included in a supported native CT backup. |
| Additional storage-managed CT mount points | Include only when the mount point's backup option is enabled and its storage supports the selected mode. |
| CT bind mounts and device mounts | Their contents are not included in native CT backups. |
| Network-mounted or external application data | Do not assume coverage; protect it at its actual storage or application layer. |

Review every guest's disk and mount configuration against the backup task and resulting archives. Snapshot mode limits downtime but does not guarantee application-consistent recovery for every database. Use supported guest-agent filesystem freeze/thaw where applicable, application-aware checkpoints or native application backups when needed, and representative restore tests. Some storage or workload configurations require another backup mode. See the [upstream backup documentation](https://github.com/proxmox/pve-docs/blob/master/vzdump.adoc) and [container documentation](https://github.com/proxmox/pve-docs/blob/master/pct.adoc).

## 5. Proxmox VE System Protection

The reference implementation uses two complementary approaches to protect the Proxmox VE installations as well as their guest workloads.

| Function | Proxmox VE A | Proxmox VE B |
| --- | --- | --- |
| Guest Backup Trigger | Native Scheduler | Native Completion Webhook |
| Guest Backup Engine | VZDump | VZDump |
| PVE System Protection | Host Configuration Backup | System Disk Backup |
| Method | PBS Client + Job-end Hook | Native VM System Image |
| Guest Backup Encryption | Enabled | Enabled |
| Guest Backup Namespace | Namespace A | Namespace B |
| Retention Management | PBS | PBS |

### A - Host Configuration Backup

The first source uses a small custom Python helper, shell hook, and systemd service to submit encrypted host configuration archives through the native `proxmox-backup-client`.

The archives include:

- System and network configuration.
- Proxmox cluster configuration (pmxcfs), captured as a consistent SQLite online backup of the configuration database.
- Package and system inventory.
- Local administration files.

The archives are encrypted and stored in the source's namespace. The online SQLite capture establishes consistency for that database, not an atomic snapshot of all host files. The helper is configuration-only, not a physical system image. See [host recovery](recovery.md#3-proxmox-ve-a---host-configuration-recovery).

### B - System Disk Backup

For the virtualized Proxmox VE installation, native VM backup protects its independently bootable system disk, EFI variables, and VM configuration. Guest-data disks are explicitly excluded from the system image because their workloads are backed up separately through native guest backups.

The encrypted system image is stored in the namespace of the source performing that image backup. The installation's own guest backups remain in its dedicated namespace.

This approach requires a virtualized Proxmox VE installation with independently bootable system storage. The system image has been verified and successfully restored in isolation.

## 6. Storage Efficiency

| Feature | Purpose |
| --- | --- |
| Deduplication | Reduce duplicate stored data chunks. |
| Compression | Reduce stored data size where possible. |
| Incremental Backup | Transfer new or changed data chunks according to the native backup mechanism. |
| Capacity Management | Track actual filesystem usage, physical backing capacity, and data growth. |

Deduplication and compression are native PBS capabilities. Actual storage savings depend on the data, change rates, and encryption keys used. Measure baseline size and daily change rates, monitor the backing filesystem and datastore headroom, and reserve capacity for long retention periods, verification, and delayed chunk reclamation. Do not assume a deduplication ratio or immediate space recovery after pruning.

## 7. Deployment

Configure the design using the native Proxmox VE and PBS interfaces:

1. Prepare dedicated backup storage and verify its persistent mount.
2. Attach a separate RAW data disk to the PBS virtual machine. Include the PBS OS disk in guest backups and exclude its datastore and staging disks.
3. Create and mount the datastore filesystem in PBS, using the dedicated data disk. Confirm the datastore is not on the system root filesystem.
4. Create the required namespaces, dedicated backup identities, API tokens, and namespace-scoped permissions.
5. Add PBS storage to each PVE source using the matching namespace and verified TLS identity.
6. Enable native client-side encryption and retain each recovery key independently.
7. Perform pilot backups, verify them, and test recovery into an isolated destination.
8. Enable the recurring guest backup and its completion trigger, where applicable, after the baseline is accepted.

These steps use the native Proxmox VE and PBS interfaces and provide a reusable deployment example.
