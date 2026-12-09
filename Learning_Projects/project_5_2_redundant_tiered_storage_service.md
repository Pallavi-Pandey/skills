# Project 5.2: Redundant Tiered Storage Service

> **Module 5 — Cloud Computing Architecture**

**Level:** Advanced | **Time:** 15–20 hours | **Stack:** Python with FastAPI, local directories or MinIO as "devices", SQLite for metadata

**Problem Statement**
Build an object storage service that keeps data safe and costs low. Objects are **replicated** across several storage devices (redundant storage), volumes grow on demand (**elastic disk provisioning**), and data moves automatically between a fast "SSD" tier and a cheap "HDD/archive" tier according to how often it is used (**cross-storage-device vertical tiering**). A device can be taken offline for maintenance without losing availability (**storage maintenance window**).

**Features**
- A REST API: `PUT`, `GET`, `DELETE` and `LIST` objects in buckets.
- Replication factor N (default 3) across device directories, with checksums.
- Read from any healthy replica (multipath access); a corrupt replica is detected and repaired automatically.
- Thin-provisioned volumes: the allocated size grows only as data is written, and usage is reported.
- A tiering engine: hot objects (accessed often) go to the SSD tier and cold objects (not accessed for X minutes) go to the HDD tier.
- Maintenance mode: drain a device by copying its replicas elsewhere, take it offline, and bring it back.
- Deduplication by content hash (dynamic data normalization).

**Requirements**
- Losing any single device loses no data, and reads keep working.
- The tiering policy (thresholds and intervals) can be configured, and every move is logged.
- A metrics endpoint reports capacity used per tier, the replica health, and the deduplication ratio.
- A test suite simulates device failure, corruption (flipping bytes in a file), and maintenance.

**Steps**
1. Design the metadata schema: object, replica location, tier, access count, and checksum.
2. Implement the API with a single device, then add N-way replication.
3. Add checksum verification and automatic repair.
4. Add thin provisioning and usage tracking.
5. Implement the tiering engine as a background job.
6. Add maintenance mode (drain and restore) and deduplication.
7. Run the failure, corruption and maintenance tests, then measure the cost saved by tiering.

**Deliverables:** Source code, the test suite and its results, the architecture diagram, and a cost and performance analysis of the tiering policy.

**Concepts:** [04 Elastic Storage & Redundancy](../module_5/theory/04_elastic_storage_and_redundancy.md), [08 Storage Workloads](../module_5/theory/08_provisioning_and_storage_workloads.md), [10 Normalization & Tiering](../module_5/theory/10_data_normalization_and_tiering.md), [12 Multipath Access](../module_5/theory/12_multipath_access_and_persistent_networks.md), [13 Storage Maintenance](../module_5/theory/13_redundant_connections_and_storage_maintenance.md)
