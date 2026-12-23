# FTRJS 2.0.1 — Fault-Tolerant Replicated Job Scheduler

**JAIN (Deemed-to-be University)**  
**Course:** Distributed Computing (25MTCSEDE52)  
**Programme:** M.Tech Cybersecurity — Semester I  
**Student:** Krish Shah — 26MTRCY005  
**Course Faculty:** Pallavi Pandey  
**Code repository:** https://github.com/playeron1/jain-dc-projects  
**Date:** 23 December 2026

## 1. Problem Statement and Objectives

Distributed job-processing systems must continue making progress when an execution worker or scheduler process fails. Without durable ownership and progress records, failures can leave jobs stuck, cause repeated work, or allow an outdated coordinator to commit stale results.

The objective of FTRJS is to build a lightweight fault-tolerant job-scheduling prototype demonstrating job submission, worker registration and heartbeats, lease-based assignment, checkpoint persistence, retry/reassignment after worker failure, and active/standby scheduler leadership with monotonically increasing fencing epochs. The demonstration workload calculates the inclusive sum of integers between a submitted start and end value.

**Scope:** FTRJS 2.0.1 is a single-host, multi-process laboratory prototype. The scheduler processes and workers share one SQLite database. It does not implement independent database replication, Raft/Paxos, quorum consensus, Byzantine fault tolerance, or production multi-host availability.

## 2. Concepts and Tools Used

| Area | Details |
|---|---|
| Distributed computing concepts | Active/standby leadership; leases and heartbeats; worker failure detection; job reassignment; checkpoint/restart; retry attempts; idempotent result commitment; epoch fencing; at-least-once execution. |
| Programming language | Python 3 (standard library). |
| Communication | HTTP with JSON payloads using Python built-in HTTP facilities. |
| Persistence | SQLite for job state, scheduler lease/epoch, worker records and checkpoints. |
| User interface | Static HTML/CSS/JavaScript dashboard and command-line interface. |
| Testing | Python unittest and controlled process termination using Windows PowerShell. |

## 3. System Design

The API/dashboard exposes job and cluster status. Two scheduler processes coordinate through a SQLite-backed lease. The scheduler holding the current lease is the leader; a leadership transition advances the epoch. Workers send heartbeats, discover the current scheduler, claim jobs, process work in chunks and persist checkpoints. When a worker lease expires, another worker can claim the job from its durable checkpoint. Scheduler endpoints use ports 8101 and 8102; the API/dashboard uses port 8000.

**Important design boundary:** both schedulers and all workers use one shared database. The schedulers are not independent replicas of durable storage. The system is suitable for local fault-injection experiments, not a claim of full distributed consensus.

## 4. Implementation

| File | Responsibility |
|---|---|
| `ftrjs/db.py` | SQLite schema and transactions: scheduler lease acquisition, epoch handling, job transitions, worker heartbeats, checkpoints and commits. |
| `ftrjs/httpnode.py` | HTTP/JSON endpoints used by schedulers, workers and control API. |
| `ftrjs/worker.py` | Worker registration/heartbeat, job polling, chunked range-sum execution and checkpoint submission. |
| `ftrjs/dashboard.py` | Embedded browser dashboard. |
| `ftrjs/process.py` | Process entry points for API, scheduler and worker roles. |
| `run.py / stop.py` | Start and stop the local multi-process deployment. |
| `cli.py` | Submit jobs and inspect jobs, workers and scheduler status. |
| `tests/test_db.py` | Unit tests for expired job lease reclamation, idempotent commit, leader epoch fencing and stale-epoch rejection. |

### Steps to Run (Windows PowerShell)

1. Extract the FTRJS-2.0.1 project folder and open PowerShell inside it.
2. Start processes: `python run.py`.
3. Open dashboard: `http://127.0.0.1:8000`.
4. In a second terminal submit: `python cli.py submit --start 1 --end 1000000`.
5. Inspect: `python cli.py jobs`, `python cli.py workers`, and `python cli.py status`.
6. Run tests: `python -m unittest discover -s tests -v`.
7. Stop with Ctrl+C in the launcher terminal, or run `python stop.py`.

The project uses Python's standard library and does not require third-party Python packages. Python 3.10+ is specified by the project README.

## 5. Testing and Results

The following are observed results from the Windows 11 demonstration. They are individual successful runs, not statistical benchmarks.

| Test / Experiment | Observed result |
|---|---|
| Unit tests | 4 tests passed: expired job lease reclamation; idempotent commit; leader epoch fencing; stale-epoch rejection. |
| Basic execution | Range 1–100 completed with result 5,050. |
| Worker crash recovery | A job over 1–100,000,000 was initially assigned to worker-3. After worker-3 was terminated, it was reassigned to worker-1; attempts increased from 1 to 2. It completed with result 5,000,000,050,000,000, matching the expected sum. |
| Scheduler failover | scheduler-b (port 8102) was terminated while leader at epoch 1. scheduler-a (port 8101) became leader and epoch advanced to 2. |
| Post-failover execution | A new job over 1–1,000,000 completed under epoch 2 with result 500,000,500,000. |

**Evidence note:** screenshots of the passing unit tests, worker-crash output, worker status, scheduler status and post-failover job output were not included in the supplied materials.

**Limitations:** tests were performed on one machine with a shared SQLite database. Repeated trials, measured recovery-time distributions, throughput benchmarks, independent-node storage replication, network partition testing and multi-host deployment remain future work.

## 6. Conclusion

FTRJS 2.0.1 demonstrates how durable job state, worker leases, checkpoints, retry tracking, scheduler leases and epoch fencing can support recovery from selected process failures. The worker-crash experiment showed reassignment and successful completion after a worker stopped. The scheduler-failover experiment showed leadership transfer from scheduler-b to scheduler-a, an epoch increase from 1 to 2, and successful execution of a new job under the replacement leader.

The project provided practical experience with process orchestration, HTTP/JSON communication, persistent state management, lease-based coordination, failure injection, checkpoint recovery and testing concurrency-related invariants. The next development phase should focus on independent storage replication or a consensus-backed metadata layer, multi-host deployment, repeated fault-injection trials and quantitative performance/recovery measurements.

**Individual contribution:** Krish Shah — project design, implementation, local deployment, unit-test execution, fault-injection experiments, result verification and documentation.
