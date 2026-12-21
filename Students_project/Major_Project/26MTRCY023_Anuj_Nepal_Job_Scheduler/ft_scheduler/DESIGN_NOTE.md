# Design Note: Fault-Tolerant Replicated Job Scheduler

## 1. Overview
This project implements a distributed job scheduler capable of executing long-running prime-counting jobs across multiple worker nodes while tolerating both **worker crashes** and **primary scheduler failures**. It combines **proactive** techniques (2-second heartbeats, worker rejuvenation after `N` jobs) and **reactive** techniques (checkpoint-restart migration, primary-to-backup replication, automatic failover, and optional majority voting).

---

## 2. Crash Faults vs. Byzantine Faults

| Dimension | Crash Fault (Fail-Stop) | Byzantine Fault (Arbitrary / Malicious) |
| :--- | :--- | :--- |
| **Behavior** | A worker or scheduler stops executing and stops sending messages (e.g., process kill, power loss, network drop). | A node stays alive and responds, but returns *corrupted*, inconsistent, or fabricated results (e.g., `count + 999`). |
| **Detection** | Heartbeat timeout detection: a worker missing 3 consecutive 2-second heartbeats (6 s total) is marked dead; a backup promotes itself after 5 s of primary silence. | Cannot be detected by heartbeats alone because the faulty worker continues sending valid heartbeats. |
| **Recovery** | Reassign the job from its last saved **checkpoint** to another healthy worker (`CHECKPOINTED` → `RUNNING`). For scheduler loss, the backup promotes itself to primary and continues from the replicated SQLite state. | Replicate each job across **3 independent workers** (`--byzantine` mode) and accept the **majority vote** ($2f + 1$ replicas tolerate $f = 1$ Byzantine fault). |
| **Cost** | Low overhead (1 worker per job + lightweight periodic checkpoints). | Higher compute cost (3× worker executions per job) in exchange for result integrity. |

---

## 3. CAP Theorem Choice: CP (Consistency + Partition Tolerance)

During a **network partition** between the primary scheduler and the backup scheduler, a distributed system cannot simultaneously guarantee both strict Consistency (C) and full Availability (A). This system prioritizes **CP (Consistency + Partition Tolerance)**:

1. **Primary-Backup Replication:** Every job submission, assignment, checkpoint update, and completion is replicated from the primary to the backup's SQLite database so both nodes hold a consistent job table.
2. **Partition Behavior:** If the backup stops receiving heartbeats or replication messages from the primary for more than `PRIMARY_TIMEOUT` (5 seconds), it assumes the primary has failed and promotes itself to **primary**. Meanwhile, workers that lose contact with the old primary fail over to the promoted node.
3. **Why Not AP?** Allowing both schedulers to accept and dispatch jobs independently during a split-brain partition would risk divergent job states and duplicate execution.
4. **Idempotency Safeguard:** Even if a lagging worker attempts to report a completion for a job that was already re-dispatched and finished after failover, the `completions` table (keyed by `(job_id, replica_id)`) ensures duplicate completion messages are safely ignored rather than double-counted.

---

## 4. Proactive & Reactive Techniques Summary

- **Proactive:**
  - **Heartbeat Health Checks:** Workers ping every 2 s; primary pings backup every 1 s.
  - **Worker Rejuvenation:** Each worker restarts itself cleanly (`os.execv`) after completing `N` jobs to clear accumulated state or memory leaks.
- **Reactive:**
  - **Checkpoint-Restart & Job Migration:** Progress is periodically persisted to the scheduler; on worker crash, another worker resumes from the last checkpoint rather than starting over.
  - **Primary-Backup Failover:** Replicated job state allows seamless takeover if the primary scheduler dies.
  - **Majority Voting (Bonus):** Protects final results against corrupted worker outputs.