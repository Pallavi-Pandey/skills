# DISTRIBUTED-TO-DO-PROJECT

Overview
--------
A multi-node distributed To-Do application built with FastAPI, SQLite, and
HTTP peer-to-peer replication.
- Each node runs on its own port with its own SQLite database.
- Write operations (POST, PATCH, DELETE) are forwarded to the configured LEADER
  node, persisted locally, and replicated asynchronously/synchronously to
  follower PEERS.
- Version counters (monotonic integer `version` per task) help detect stale
  updates and support conflict-aware reads.

Setup (Windows PowerShell / Linux / macOS)
------------------------------------------
1. Create and activate a virtual environment:
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux / macOS:
   source .venv/bin/activate

2. Install dependencies:
   pip install -r requirements.txt

Running a 3-Node Cluster (Localhost)
------------------------------------
Open 3 terminals (with the venv activated) and start one node per terminal:

Terminal 1 (Leader - Node A):
  set NODE_ID=node-a
  set PORT=8001
  set DB_PATH=todo_node_a.db
  set LEADER_URL=http://127.0.0.1:8001
  set PEERS=http://127.0.0.1:8002,http://127.0.0.1:8003
  uvicorn app.main:app --host 127.0.0.1 --port 8001

Terminal 2 (Follower - Node B):
  set NODE_ID=node-b
  set PORT=8002
  set DB_PATH=todo_node_b.db
  set LEADER_URL=http://127.0.0.1:8001
  set PEERS=http://127.0.0.1:8001,http://127.0.0.1:8003
  uvicorn app.main:app --host 127.0.0.1 --port 8002

Terminal 3 (Follower - Node C):
  set NODE_ID=node-c
  set PORT=8003
  set DB_PATH=todo_node_c.db
  set LEADER_URL=http://127.0.0.1:8001
  set PEERS=http://127.0.0.1:8001,http://127.0.0.1:8002
  uvicorn app.main:app --host 127.0.0.1 --port 8003

(On Linux/macOS/Zsh, replace `set VAR=val` with `export VAR=val`.)

Example API Calls
-----------------
Health check:
  curl http://127.0.0.1:8002/health

Create a task (sent to follower, forwarded to leader, replicated to peers):
  curl -X POST http://127.0.0.1:8002/tasks -H "Content-Type: application/json" -d "{\"title\":\"Finish lab report\"}"

List tasks from any node:
  curl http://127.0.0.1:8003/tasks

Mark task done:
  curl -X PATCH http://127.0.0.1:8002/tasks/1 -H "Content-Type: application/json" -d "{\"completed\":true}"

Delete task:
  curl -X DELETE http://127.0.0.1:8001/tasks/1



Drive Link:

https://drive.google.com/drive/folders/1-rGIn1AO8fxPvQ8_StJ9c2mLxKAkTA9A?usp=sharing
