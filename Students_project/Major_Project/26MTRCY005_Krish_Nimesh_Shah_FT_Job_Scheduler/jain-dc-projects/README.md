# FTRJS 2.0 — Lightweight Fault-Tolerant Job Scheduler

A small, dependency-light distributed-systems lab. It uses Python's standard library only: HTTP/JSON for node communication, SQLite for durable state, and a static HTML dashboard. No gRPC, Protobuf, FastAPI, React, Node.js, or native build tools are required.

## What it demonstrates

- Active/standby scheduler leadership using a SQLite lease and monotonically increasing fencing epoch.
- Worker registration and heartbeats.
- Leased job assignment and reassignment after a worker disappears.
- Checkpointed range-sum jobs.
- Idempotent durable result commits.
- At-least-once execution with fenced, idempotent result commitment.
- Fault injection by stopping a worker or scheduler process.

> **Scope:** The two schedulers and workers share one SQLite database file and are intended for a single-machine or shared-filesystem lab. This is not Raft/Paxos and is not a production multi-host consensus system. SQLite must be on a filesystem with reliable local locking; do not use this design as a cross-region database. The scheduler pair uses a shared lease, not quorum consensus. A network partition can still create availability limitations. Job execution is at-least-once; exactly-once external side effects are not guaranteed.

## Requirements

- Python 3.10 or newer (3.11+ recommended).
- Windows, Linux, or macOS.
- No third-party Python packages.

## Windows quick start

Open PowerShell in this folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python .un.py
```

The launcher starts an API/dashboard, two scheduler processes, and three workers. Open http://127.0.0.1:8000.

Stop with `Ctrl+C` in the launcher window. If processes remain, use `python .\stop.py`.

## Submit jobs

In another terminal:

```powershell
python .\cli.py submit --start 1 --end 1000000
python .\cli.py jobs
python .\cli.py status
```

A job calculates the sum of integers from `start` through `end`. Checkpoints are saved periodically so an expired worker lease can be reassigned.

## Fault-injection experiments

1. Submit a sufficiently large job.
2. Run `python cli.py workers` and note a worker PID.
3. Kill that worker process from PowerShell: `Stop-Process -Id <PID> -Force`.
4. Wait for the job lease to expire; another worker should claim it from the last durable checkpoint.
5. Kill the active scheduler PID shown by `python cli.py status`.
6. The standby scheduler should acquire the expired lease and increment the epoch. Workers discover the current leader by querying both scheduler endpoints.

The lease defaults are deliberately short for lab experiments. See `config.py` to tune them.

## Tests

```powershell
python -m unittest discover -s tests -v
```

Tests use temporary SQLite databases and do not start network services.

## Project layout

- `ftrjs/db.py` — schema, transactions, lease election, job claims, checkpoints, commits.
- `ftrjs/httpnode.py` — standard-library HTTP API for schedulers and control dashboard.
- `ftrjs/worker.py` — worker process and checkpointed job execution.
- `ftrjs/dashboard.py` — embedded static dashboard page.
- `run.py` — local multi-process launcher.
- `stop.py` — stop processes recorded by the launcher.
- `cli.py` — submit and inspect jobs/workers.
- `tests/` — deterministic persistence and fencing tests.

## Consistency and failure semantics

A scheduler must hold the current database lease and epoch to claim or commit jobs. A new leader increments the epoch. Requests from older epochs are rejected. A worker's job lease allows reassignment after a crash. A job may execute more than once if a worker fails after performing work but before committing; the database accepts only one durable result per job ID. For tasks with external side effects, the task itself must use an idempotency key or transactional outbox pattern.
