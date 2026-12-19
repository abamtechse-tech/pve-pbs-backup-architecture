# 04 - Recovery

This section describes the native recovery methods and the observed restore-test results for the reference implementation.

## 1. Recovery Architecture

![Recovery architecture](diagrams/recovery-architecture.svg)

The recovery path depends on whether the affected component is a guest workload, the host configuration, or a virtualized Proxmox VE system image.

## 2. Guest Recovery

Use native Proxmox VE restore operations with the encrypted backups stored in PBS.

1. Select the required snapshot and inspect its native verification state and expected disks or mounts.
2. Use the original encryption key and restore to an unused guest ID or another approved isolated destination.
3. Complete the isolation checklist below **before the first boot**.
4. Boot the isolated guest, validate its operating system, files, network configuration and services, then perform a representative application request without contacting production dependencies unintentionally.
5. Reconcile differences, record the snapshot and test result, and reconnect only after acceptance.

After successful isolated validation, recovery to the original guest ID may be performed when required. Restore over an original guest can replace disks and snapshots; an existing disk snapshot is not a guaranteed rollback. Establish a separate recovery path and acceptable downtime or data loss, then stop the original guest gracefully before an authorized overwrite.

### Recovery isolation checklist

- Use an unused guest ID or a dedicated recovery host; disable automatic start and HA actions before first boot.
- Disconnect virtual NICs or attach only to a verified isolated network. Prevent duplicate machine identity, MAC/IP, DNS, authentication, and application side effects.
- Confirm restored disks belong only to the recovery instance. Do not attach surviving production guest-data volumes or allow simultaneous writers.
- For a restored hypervisor, prevent its own guest autostart, HA, backup scheduling and other automatic actions **before its first operational boot**. Use an isolated recovery environment or offline/recovery-mode configuration appropriate to the installed version; do not rely on missing disks as the isolation mechanism.
- Reconcile guest definitions, storage mappings, firmware, network identity and service configuration. Validate startup and data on isolated storage before allowing production access.
- Reconnect deliberately, with a plan for surviving original workloads. Remove only identified temporary test resources after acceptance; retain verified backups and recovery keys.

Container backup and restore are distinct tests; a successful VM restore is not evidence of CT recovery.

## 3. Proxmox VE A - Host Configuration Recovery

Use the native `proxmox-backup-client` to restore the host configuration archives.

| Content | Validation Method |
| --- | --- |
| System Configuration | File comparison |
| Network Configuration | Configuration comparison |
| pmxcfs Database | SQLite integrity check and row-count comparison |
| Configuration Files | SHA-256 comparison |
| System Inventory | Inventory comparison |

### Coverage and reconstruction boundary

| Included by the helper | Not included as a full system image |
| --- | --- |
| `/etc` within the archive's filesystem boundary | Complete root filesystem, separate mounted filesystems and partitions |
| Separate online SQLite copy of the pmxcfs database | Bootloader, partition table, EFI image, full disk reconstruction |
| Package, version and device inventory | Automatic package installation or hardware migration |
| Local administration and root SSH files when present | Complete physical-host disaster recovery |

The client does not cross filesystem mount points by default; the separate database archive protects the pmxcfs configuration rather than relying on a live `/etc/pve` copy. SQLite consistency does not establish a simultaneous snapshot of every host file.

Restore archives into a protected temporary directory. Validate the database hash, SQLite integrity and nonempty configuration-tree rows, and review the recovered files. Reconstruct a compatible PVE system before applying anything. Preserve the fresh configuration and reconcile cluster membership, node identity, package versions, storage mappings, interface names, filesystem UUIDs, certificates and access settings. Do not blindly overwrite `/etc` or replace an active pmxcfs database. Any database replacement requires an isolated, version-compatible recovery procedure with the relevant cluster service stopped and a rollback copy of the fresh database. Use the supported PVE recovery procedure for the actual cluster context. Archive validation has been demonstrated; service-level bare-metal reconstruction has not.

## 4. Proxmox VE B - System Disk Recovery

Use native VM restore to recover the encrypted system image of the virtualized Proxmox VE installation.

![System disk recovery](diagrams/system-disk-recovery.svg)

The system image includes the independently bootable system disk, EFI variables, and VM configuration. Restore and validate the system in isolation, using the checklist above before boot. Preserve firmware and Secure Boot settings where applicable. A historical isolated system-image test booted successfully, but the recovered hypervisor attempted to autostart configured guests; absence of their data disks prevented their startup. This is why autostart suppression and storage isolation are essential. The successful boot did not prove complete guest-data reconstruction.

If guest storage was lost, provision only new identified empty storage, reconcile the restored storage and guest definitions, then recover workloads from their own verified backups with the appropriate keys. Do not initialize surviving data disks or start duplicate production guests. Rebuild and validate network and service dependencies before reconnecting.

## 5. PBS Recovery

Separating the PBS operating system from its datastore allows a compatible PBS environment to be reconstructed if backup storage survives. A PBS OS snapshot held only in its own unavailable datastore is not an independent bootstrap route.

### Bootstrap from surviving backup storage

1. Establish which source and backup disks, metadata, keys and bootstrap records survived. Stop conflicting writes and preserve the surviving datastore.
2. Reconstruct a compatible PBS environment using independently held installation/bootstrap records or a separately available system recovery path. Do not depend on accessing the unavailable PBS OS backup first.
3. Identify the correct backing storage and attach the surviving filesystem with its persistent mount. Verify filesystem identity, permissions and datastore path; never format or initialize a surviving disk.
4. Use the installed PBS version's supported existing-datastore reuse procedure (the local datastore creation option `--reuse-datastore true`; see [PBS storage](https://pbs.proxmox.com/docs/storage.html) and [command reference](https://pbs.proxmox.com/docs/command-syntax.html)). Ensure only one active PBS instance accesses the datastore.
5. Re-establish authorized users/tokens, ACLs, TLS identity/trust and namespace access. Preserve backup group ownership or reconcile it through a supported administrative procedure.
6. Retrieve the independently held original encryption keys, inspect existing snapshots and verification state, and restore the required systems to isolated destinations.
7. Validate recovery before resuming scheduling, maintenance and production connectivity.

Keep an independent bootstrap record of compatible versions, mount identities, datastore and namespace names, recovery access, TLS trust and key custody. This procedure is a documented recovery plan; see [validation](validation.md) for the demonstrated scope.

## 6. Recovery Validation

### Observed results

| Test | Result |
| --- | --- |
| VM restore to an isolated destination | Passed |
| Restore of the tested VM to its original guest ID | Passed |
| Normal boot of the restored VM | Passed |
| Service startup and representative application connectivity | Passed |
| Host configuration archive recovery in isolation | Passed |
| Restored pmxcfs database integrity | Passed |
| Isolated restore of the virtualized PVE system image | Passed |
| Secure Boot of the restored PVE system | Passed |

All 25 sampled configuration files matched in the tested guest recovery. All 12 sampled critical configuration files matched in the isolated PVE system-image recovery. The host configuration archive tests also confirmed the restored database hash, SQLite integrity and matching nonzero row counts.

The tested original VM recovered its operating system, services, and application connectivity without manual repair.

These results apply to the tested restore scenarios. External routing and firewall services remained available during the tested application recovery; they were not recovered from the guest snapshot. Native restoration can renew a VM generation identifier. The tests do not establish complete recovery of every workload or the entire physical host.

### Encryption and verification

A completed backup, a server-verified snapshot, a successful client restore and an independent-key recovery test establish different properties. Without the encryption key, PBS verifies encrypted chunk CRC-32 values, not the original plaintext digest. Recover using an independently held original key and compare representative contents and application behavior. The historical tests used available original keys, not a demonstrated independent-key-only recovery. See [security and key custody](security.md) and [validation](validation.md).
