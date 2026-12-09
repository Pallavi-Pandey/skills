# Project 2.1: Fault-Tolerant Replicated Job Scheduler

> **Module 2 — Fault Tolerance and Security in Distributed Systems**

**Level:** Intermediate | **Time:** 12–15 hours | **Stack:** Python sockets or gRPC, JSON or SQLite

**Problem Statement**
A scheduler hands long-running jobs (for example, counting primes in a range) to worker nodes. Workers can crash at any time, and the scheduler itself can fail. Design the system so that no job is lost and no job's result is counted twice. Use both **reactive** (checkpoint-restart, job migration, replication) and **proactive** (heartbeat health checks, rejuvenation) techniques.

**Features**
- A primary scheduler and a backup scheduler; the job table is replicated from the primary to the backup.
- Workers send a heartbeat every 2 seconds; a worker that misses 3 heartbeats is marked dead (crash fault).
- Workers checkpoint their progress periodically; a failed job restarts from its last checkpoint on another worker (job migration).
- Failover: the backup takes over when the primary stops sending heartbeats.
- Proactive rejuvenation: a worker is restarted after N jobs to clear accumulated state.
- (Bonus) Byzantine fault: run the same job on 3 workers and accept the majority result.

**Requirements**
- Kill a worker during a job and show that the job completes elsewhere from its checkpoint.
- Kill the primary scheduler and show that the backup continues with no lost jobs.
- Results are idempotent: a duplicate completion message does not double-count.
- A dashboard or CLI shows each job's state (`PENDING`, `RUNNING`, `CHECKPOINTED`, `DONE`, `FAILED`).
- State in the CAP terms you chose: what the system does during a partition between the primary and the backup.

**Steps**
1. Define the job model and the job states.
2. Build the scheduler and worker with job dispatch and result collection.
3. Add heartbeats and failure detection.
4. Add checkpoint saving and restart-from-checkpoint on another worker.
5. Add primary-to-backup replication of the job table, then failover.
6. Add rejuvenation and (bonus) majority voting.
7. Write a fault-injection script that kills random processes, then record recovery times.

**Deliverables:** Source code, the fault-injection script, a recovery-time table, and a one-page note on crash vs. Byzantine faults and the consistency choice you made.

**Concepts:** [01 Fault Classification](../module_2/theory/01_fault_classification.md), [02 Fault Tolerance Approaches](../module_2/theory/02_fault_tolerance_approaches.md), [03 Consistency](../module_2/theory/03_consistency.md)
