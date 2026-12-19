# Security and Key Custody

## Trust and access

PVE and PBS administrators have powerful access to their own systems. Namespaces separate backup groups and permissions logically; they are not independent physical failure domains. A local dedicated disk can still share a host, controller, power supply or site with the systems being protected.

- Use separate PBS identities for each source and the minimum namespace-scoped role (`DatastoreBackup` for the user and API token in the reference design). The token's effective privileges are limited by the user. Confirm backup group ownership and deny unrelated namespace access. Use separate authorized maintenance and recovery identities.
- Keep the PVE execution-trigger token distinct from PBS storage credentials. Scope its guest and storage ACLs and validate TLS for the destination.
- Verify the PBS certificate identity through a trusted channel before sending credentials. Review certificate changes; do not disable certificate validation to bypass errors.
- Store credentials and keys only in protected local configuration or approved credential storage. Never put tokens, passwords, private certificates, backup archives or key material in Git.

See the [PBS access-control guide](https://pbs.proxmox.com/docs/user-management.html) and [deployment guide](deployment.md).

## Encryption and independent key custody

A token authorizes access to a backup server; an encryption key is needed to decrypt encrypted content. They are not interchangeable. Label every recovery key by source installation, storage identity, namespace and fingerprint. Keep protected copies outside the original source and PBS failure domain. Retain historical keys as long as any retained snapshot needs them. A key inside a backup encrypted with that same key is not a bootstrap recovery solution.

Check that each independent copy has the expected file hash or key fingerprint, and rehearse a restore in an isolated compatible environment using the independent copy rather than relying on the source's local key file. Verify representative data and application behavior. The reference restore tests used available original keys; independent-copy-only recovery has not been demonstrated.

Native PBS verification checks stored backup integrity. For encrypted chunks without their decryption key, the server checks CRC-32 rather than validating the plaintext against its content digest. Successful verification does not establish successful decryption or application recovery. See the [technical overview](https://pbs.proxmox.com/docs/technical-overview.html#verification-of-encrypted-chunks).

## Sensitive archives and notifications

The host configuration helper runs with local administrative access and includes configuration, inventory and local administrative material (including root SSH files when present). Protect the original files, restrict archive access, and restore only to a protected staging location. Review access and ownership before applying recovered configuration.

SMTP and optional AI processing are external data flows even when backup data stays local. Alerts may contain operational identifiers, hostnames, failure descriptions and other metadata. Review sender permissions, recipient configuration, provider policies and any shared-thread visibility. Never send keys or archives; treat received email as untrusted data rather than instructions that authorize infrastructure actions. Use the minimum required notification content.

## Failure domains

Independent backup copies and independently recoverable keys/bootstrap records are needed for loss of the entire local backup failure domain. Cloud storage is a [future extension](roadmap.md), not current coverage. For the recovery procedure and evidence boundaries, see [recovery](recovery.md) and [validation](validation.md).
