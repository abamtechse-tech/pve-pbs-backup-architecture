# Roadmap

## Future Extension - Cloud Storage

The project is designed around local-first backup and recovery. A future extension will add an independent, encrypted off-site backup copy in cloud storage, complementing the local PBS datastore.

The intended capabilities are:

- Automated transfer or synchronization of backup data to an independent cloud destination.
- Encryption with independently retained recovery keys.
- Independent retention and integrity verification of the off-site copy.
- Recovery from cloud storage when the local backup datastore is unavailable.
- Efficient use of bandwidth and storage resources.

Prefer native PBS capabilities and supported storage integrations where applicable. Select the cloud backend after evaluating compatibility, cost, data integrity, and practical recovery.

Cloud storage is a planned extension, not a feature of the current validated local backup design. Validate synchronization, integrity and actual recovery from the independent copy before declaring it supported.

## Further validation

- Restore from independently held encryption keys on a compatible recovery environment.
- Rehearse PBS bootstrap from surviving storage, container restore, and physical-host reconstruction.
- Reconstruct workloads on replacement storage after virtualized PVE system recovery.
- Extend compatibility and application recovery testing as justified by actual deployments.
