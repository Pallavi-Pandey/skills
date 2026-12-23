# Distributed Job Queue & Lease-Based Worker Cluster

A fault-tolerant distributed task execution system built with **FastAPI**, **SQLite (WAL)**, and **HTTPX** worker nodes.

## Features
- Idempotent task submission (`idempotency_key`)
- Atomic lease acquisition using SQLite `BEGIN IMMEDIATE`
- Background worker heartbeats to renew active leases
- Automatic lease-expiry requeueing and dead-letter handling
- Audit log of every state transition

## Run Locally (3 Terminals)

1. Start Coordinator:
   `uvicorn src.coordinator:app --host 127.0.0.1 --port 8000`
2. Start Worker 1:
   `python src/worker.py --worker-id worker-1 --lease-sec 10 --fail-rate 0.2`
3. Start Worker 2:
   `python src/worker.py --worker-id worker-2 --lease-sec 10 --fail-rate 0.1`
4. Submit jobs (PowerShell / curl):
   `curl -X POST http://127.0.0.1:8000/tasks -H "Content-Type: application/json" -d "{\"payload\":\"scan-subnet-10.0.0.0/24\",\"idempotency_key\":\"job-001\"}"`
5. Inspect cluster status:
   `curl http://127.0.0.1:8000/cluster/status`



Drive Link:


https://drive.google.com/drive/folders/1YdiOXdL4HlOfj5a9sgscT57dzuzMrUyZ?usp=sharing
