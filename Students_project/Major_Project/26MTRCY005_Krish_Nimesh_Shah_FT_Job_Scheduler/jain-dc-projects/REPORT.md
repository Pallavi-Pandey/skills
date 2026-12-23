# FTRJS 2.0 — Experiment Plan

## Aim
Evaluate a lightweight primary/standby job scheduler with durable job state, worker leases, checkpoint/restart and epoch-fenced result commits.

## Architecture
Two scheduler processes compete for a lease stored in SQLite. The lease owner is the active scheduler; the other remains standby. A leadership change increments a monotonically increasing epoch. Workers discover the active scheduler through its role endpoint, claim leased jobs, checkpoint progress and submit results. The dashboard/API reads the same durable SQLite state.

## Fault model and limitations
This version targets crash-stop process failures. It does not implement Byzantine fault tolerance, Raft, Paxos, quorum replication or multi-host consensus. Both schedulers and workers share one SQLite database on one host. The shared database serializes leadership changes for this lab. This design does not survive loss of the host/database and is not safe to stretch across an unreliable network filesystem.

Execution is at-least-once: a task can be repeated if a worker fails after computing but before committing. Result commitment is idempotent by job ID and fenced by scheduler epoch. External side effects require their own idempotency mechanism.

## Experiments
Run each experiment at least five times and record measured values; do not substitute configured timeouts for measurements.

| Experiment | Trigger | Recovery time (s) | Jobs lost? | Notes |
|---|---|---:|---|---|
| Worker crash during execution | Kill worker PID | TBD | TBD | Record checkpoint and attempts |
| Active scheduler crash | Kill leader PID | TBD | TBD | Observe new leader and epoch |
| Duplicate completion | Replay completion request | TBD | No duplicate commit expected | Check commits table |
| Worker lease expiry | Stop heartbeats | TBD | TBD | Observe reassignment |

## Metrics
- Failure detection time: failure trigger to worker/scheduler status transition.
- Recovery time: failure trigger to job completion.
- Attempts per job.
- Checkpoint progress at failure.
- Job completion rate under repeated crashes.
- Scheduler overhead and throughput.

## Expected conclusion
The prototype illustrates how leases, fencing epochs, checkpoints and idempotent commits improve crash recovery. Actual conclusions must be based on recorded measurements.
