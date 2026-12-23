import os
import sqlite3
import time
import uuid
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

DB_PATH = os.getenv("CLUSTER_DB", "cluster_tasks.db")
DEFAULT_LEASE_SEC = int(os.getenv("LEASE_SEC", "15"))

app = FastAPI(title="Distributed Task Coordinator", version="1.1.0")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                idempotency_key TEXT UNIQUE,
                payload TEXT NOT NULL,
                status TEXT NOT NULL,
                worker_id TEXT,
                lease_expires_at REAL,
                attempts INTEGER NOT NULL DEFAULT 0,
                max_attempts INTEGER NOT NULL DEFAULT 3,
                result TEXT,
                updated_at REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL,
                event TEXT NOT NULL,
                worker_id TEXT,
                ts REAL NOT NULL
            )
            """
        )
        conn.commit()


init_db()


class SubmitTaskRequest(BaseModel):
    payload: str
    idempotency_key: Optional[str] = None
    max_attempts: int = 3


class LeaseRequest(BaseModel):
    worker_id: str
    lease_seconds: int = DEFAULT_LEASE_SEC


class HeartbeatRequest(BaseModel):
    worker_id: str
    lease_seconds: int = DEFAULT_LEASE_SEC


class CompleteRequest(BaseModel):
    worker_id: str
    result: str
    success: bool = True


def record_audit(
    conn: sqlite3.Connection,
    task_id: str,
    event: str,
    worker_id: Optional[str],
) -> None:
    conn.execute(
        "INSERT INTO audit_log (task_id, event, worker_id, ts) VALUES (?, ?, ?, ?)",
        (task_id, event, worker_id, time.time()),
    )


def requeue_expired_leases(conn: sqlite3.Connection) -> int:
    now = time.time()
    expired = conn.execute(
        """
        SELECT task_id, worker_id, attempts, max_attempts
        FROM tasks
        WHERE status = 'LEASED'
          AND lease_expires_at IS NOT NULL
          AND lease_expires_at < ?
        """,
        (now,),
    ).fetchall()

    count = 0
    for row in expired:
        if row["attempts"] >= row["max_attempts"]:
            conn.execute(
                """
                UPDATE tasks
                SET status = 'DEAD_LETTER', lease_expires_at = NULL, updated_at = ?
                WHERE task_id = ?
                """,
                (now, row["task_id"]),
            )
            record_audit(conn, row["task_id"], "MOVED_TO_DEAD_LETTER", row["worker_id"])
        else:
            conn.execute(
                """
                UPDATE tasks
                SET status = 'PENDING', worker_id = NULL, lease_expires_at = NULL, updated_at = ?
                WHERE task_id = ?
                """,
                (now, row["task_id"]),
            )
            record_audit(conn, row["task_id"], "LEASE_EXPIRED_REQUEUED", row["worker_id"])
        count += 1
    return count


@app.get("/")
def root():
    return {
        "service": "Distributed Task Coordinator",
        "status": "running",
        "endpoints": [
            "GET /",
            "GET /docs",
            "GET /cluster/status",
            "POST /tasks",
            "POST /tasks/lease",
            "POST /tasks/{task_id}/heartbeat",
            "POST /tasks/{task_id}/complete",
        ],
    }


@app.post("/tasks")
def submit_task(req: SubmitTaskRequest):
    now = time.time()
    task_id = str(uuid.uuid4())
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE;")
        if req.idempotency_key:
            existing = conn.execute(
                "SELECT task_id, status FROM tasks WHERE idempotency_key = ?",
                (req.idempotency_key,),
            ).fetchone()
            if existing:
                conn.commit()
                return {
                    "task_id": existing["task_id"],
                    "status": existing["status"],
                    "deduplicated": True,
                }

        conn.execute(
            """
            INSERT INTO tasks (task_id, idempotency_key, payload, status, max_attempts, updated_at)
            VALUES (?, ?, ?, 'PENDING', ?, ?)
            """,
            (task_id, req.idempotency_key, req.payload, req.max_attempts, now),
        )
        record_audit(conn, task_id, "SUBMITTED", None)
        conn.commit()
    return {"task_id": task_id, "status": "PENDING", "deduplicated": False}


@app.post("/tasks/lease")
def lease_task(req: LeaseRequest):
    now = time.time()
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE;")
        requeue_expired_leases(conn)
        row = conn.execute(
            """
            SELECT task_id, payload, attempts, max_attempts
            FROM tasks
            WHERE status = 'PENDING'
            ORDER BY updated_at ASC
            LIMIT 1
            """
        ).fetchone()
        if not row:
            conn.commit()
            return {"task": None}

        new_attempts = row["attempts"] + 1
        expires_at = now + req.lease_seconds
        conn.execute(
            """
            UPDATE tasks
            SET status = 'LEASED',
                worker_id = ?,
                lease_expires_at = ?,
                attempts = ?,
                updated_at = ?
            WHERE task_id = ?
            """,
            (req.worker_id, expires_at, new_attempts, now, row["task_id"]),
        )
        record_audit(conn, row["task_id"], f"LEASED_ATTEMPT_{new_attempts}", req.worker_id)
        conn.commit()
        return {
            "task": {
                "task_id": row["task_id"],
                "payload": row["payload"],
                "attempt": new_attempts,
                "lease_expires_at": expires_at,
            }
        }


@app.post("/tasks/{task_id}/heartbeat")
def heartbeat(task_id: str, req: HeartbeatRequest):
    now = time.time()
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE;")
        row = conn.execute(
            "SELECT status, worker_id FROM tasks WHERE task_id = ?",
            (task_id,),
        ).fetchone()
        if not row or row["status"] != "LEASED" or row["worker_id"] != req.worker_id:
            conn.rollback()
            raise HTTPException(status_code=409, detail="Lease not owned or task no longer leased")
        new_expiry = now + req.lease_seconds
        conn.execute(
            "UPDATE tasks SET lease_expires_at = ?, updated_at = ? WHERE task_id = ?",
            (new_expiry, now, task_id),
        )
        conn.commit()
    return {"task_id": task_id, "lease_expires_at": new_expiry}


@app.post("/tasks/{task_id}/complete")
def complete_task(task_id: str, req: CompleteRequest):
    now = time.time()
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE;")
        row = conn.execute(
            "SELECT status, worker_id, attempts, max_attempts FROM tasks WHERE task_id = ?",
            (task_id,),
        ).fetchone()
        if not row:
            conn.rollback()
            raise HTTPException(status_code=404, detail="Task not found")
        if row["status"] != "LEASED" or row["worker_id"] != req.worker_id:
            conn.rollback()
            raise HTTPException(status_code=409, detail="Worker does not hold active lease")

        if req.success:
            final_status = "COMPLETED"
            event = "COMPLETED"
        elif row["attempts"] >= row["max_attempts"]:
            final_status = "DEAD_LETTER"
            event = "FAILED_DEAD_LETTER"
        else:
            final_status = "PENDING"
            event = "FAILED_REQUEUED"

        conn.execute(
            """
            UPDATE tasks
            SET status = ?, result = ?, lease_expires_at = NULL, updated_at = ?
            WHERE task_id = ?
            """,
            (final_status, req.result, now, task_id),
        )
        record_audit(conn, task_id, event, req.worker_id)
        conn.commit()
    return {"task_id": task_id, "status": final_status}


@app.get("/cluster/status")
def cluster_status():
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE;")
        requeue_expired_leases(conn)
        counts = conn.execute(
            "SELECT status, COUNT(*) AS cnt FROM tasks GROUP BY status"
        ).fetchall()
        events = conn.execute(
            "SELECT task_id, event, worker_id, ts FROM audit_log ORDER BY id DESC LIMIT 25"
        ).fetchall()
        conn.commit()
    return {
        "counts": {r["status"]: r["cnt"] for r in counts},
        "recent_events": [dict(r) for r in events],
    }
