# Backup Architecture for Proxmox VE and PBS

A native-first backup and recovery architecture for Proxmox VE (PVE) and Proxmox Backup Server (PBS), designed for individuals, home labs, and small businesses.

## Overview

This project was built and tested using available infrastructure resources, with an emphasis on practical recovery, storage separation, and native automation rather than a new backup engine.

It brings together the native capabilities of Proxmox VE and PBS in a reusable reference design for local-first backup and recovery. The core design can be deployed with one PVE source or extended to two sources using a native completion webhook.

## Architecture

![Backup Architecture for Proxmox VE and PBS](docs/diagrams/system-architecture.svg)

The reference design separates system and workload storage from dedicated backup storage. PBS manages encrypted backup snapshots, verification, retention, and garbage collection, while PVE manages backup execution and guest recovery.

## Key Features

- Native VZDump backups for virtual machines and containers.
- Dedicated backup storage and separation of the PBS system disk from its datastore.
- Per-source namespaces, scoped API identities, and client-side encryption.
- Native host configuration archives coordinated by a small custom PBS client helper, shell hook, and systemd service, or native system-image protection for a virtualized PVE installation.
- Sequential backup triggering through native completion notifications, with a documented missing-execution and retry procedure.
- Automatic verification of new backups, scheduled verification, centralized retention, and garbage collection.
- Authenticated email alerts through a replaceable SMTP relay (Cloudflare in the reference implementation), with optional owner-configured ChatGPT Dot analysis.

## Recovery Validation

The reference implementation has been tested through actual backup and restore operations.

| Recovery or validation test | Observed result |
| --- | --- |
| Encrypted VM and container backups | Passed |
| Native PBS snapshot verification | Passed |
| Isolated VM restore and boot | Passed |
| Restore of a tested VM to its original guest ID | Passed |
| Service startup and representative application connectivity | Passed |
| Host configuration archive recovery and database integrity | Passed |
| Isolated PVE system-image restore and Secure Boot | Passed |

All 25 sampled configuration files matched in the tested guest recovery. All 12 sampled critical configuration files matched in the isolated PVE system-image recovery. The tested VM recovered its services without manual repair.

These results apply to the scenarios tested. Container restore, independent key-copy recovery, and complete physical-host recovery have not been established. Local storage alone does not protect against loss of the complete backup failure domain. See [validation and compatibility](docs/validation.md).

## Documentation

| Section | Contents |
| --- | --- |
| [01 - Architecture](docs/architecture.md) | Design principles, components, and backup workflow |
| [02 - Backup & Storage](docs/backup-storage.md) | Storage layout, namespaces, encryption, and backup coverage |
| [03 - Operations](docs/operations.md) | Scheduling, sequencing, verification, retention, and maintenance |
| [04 - Recovery](docs/recovery.md) | Recovery methods and observed restore-test results |
| [05 - Monitoring & Notifications](docs/monitoring.md) | Native alerts, SMTP relay, and optional AI integration |
| [Deployment Guide](docs/deployment.md) | Practical steps to reproduce the reference design |
| [Security](docs/security.md) | Trust, access, encryption keys, and notification privacy |
| [Validation & Compatibility](docs/validation.md) | Tested versions, historical results, and evidence boundaries |
| [Troubleshooting](docs/troubleshooting.md) | Missing backups, safe retries, storage, and recovery issues |
| [Roadmap](docs/roadmap.md) | Future extensions |

## Getting Started

Start with the [architecture](docs/architecture.md), then follow the [deployment guide](docs/deployment.md) to configure an existing Proxmox VE and PBS environment.

The repository includes the [host configuration backup helper](scripts/pbs-host-config-backup), its [VZDump hook](scripts/pbs-host-config-backup-hook), and a [systemd service example](configs/examples/pbs-host-config-backup@.service). Review and adapt the example identifiers to your environment before use. The helper requires Python 3.11 or later; the reference environment and validation limits are listed in [compatibility](docs/validation.md#compatibility).

## Offline Validation

Run `python3 -B tests/test_integration.py -v` to exercise the helper and hook with synthetic data and mocked native commands. No live PVE/PBS access or administrator privileges are required for these tests. They do not replace a deployment pilot or restore rehearsal.

## Roadmap

A future extension will add an independent encrypted off-site backup copy in cloud storage, with automated synchronization, verification, retention, and tested recovery from that copy.

See the [roadmap](docs/roadmap.md).

## Project Independence

This is an independent, unofficial reference architecture for Proxmox VE and Proxmox Backup Server. It is not affiliated with or endorsed by Proxmox Server Solutions GmbH. Proxmox is a registered trademark of its owner; the name is used descriptively to identify compatible software. No upstream logos are used. See the [upstream trademark guidance](https://www.proxmox.com/en/about/company-details/media-kit).

## AI-Assisted Development

This project was developed with the assistance of OpenAI ChatGPT and Codex throughout the research, architecture design, implementation, troubleshooting, testing, and documentation phases.

Project direction, architectural decisions, and final acceptance remained under human supervision, with the reference implementation validated through real infrastructure operations and recovery tests.

## License

This project is licensed under the [MIT License](LICENSE). Third-party software, including Proxmox VE and Proxmox Backup Server, remains subject to its own licensing terms.
