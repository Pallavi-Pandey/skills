import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any


class TodoStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    completed INTEGER NOT NULL DEFAULT 0,
                    version INTEGER NOT NULL DEFAULT 1,
                    deleted INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def list_tasks(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, title, completed, version, updated_at
                FROM tasks
                WHERE deleted = 0
                ORDER BY updated_at DESC
                """
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "title": r["title"],
                    "completed": bool(r["completed"]),
                    "version": r["version"],
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            r = conn.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            if not r:
                return None
            return dict(r)

    def apply_record(self, record: dict[str, Any]) -> dict[str, Any]:
        """Apply a versioned record using Last-Write-Wins by monotonic version."""
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT version FROM tasks WHERE id = ?", (record["id"],)
            ).fetchone()
            incoming_version = int(record["version"])
            if existing and int(existing["version"]) >= incoming_version:
                row = conn.execute(
                    "SELECT id, title, completed, version, deleted, updated_at FROM tasks WHERE id = ?",
                    (record["id"],),
                ).fetchone()
                return dict(row)

            updated_at = record.get("updated_at") or self._now_iso()
            conn.execute(
                """
                INSERT INTO tasks (id, title, completed, version, deleted, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    completed = excluded.completed,
                    version = excluded.version,
                    deleted = excluded.deleted,
                    updated_at = excluded.updated_at
                """,
                (
                    record["id"],
                    record["title"],
                    1 if record.get("completed") else 0,
                    incoming_version,
                    1 if record.get("deleted") else 0,
                    updated_at,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT id, title, completed, version, deleted, updated_at FROM tasks WHERE id = ?",
                (record["id"],),
            ).fetchone()
            return dict(row)

    def create_task(self, task_id: str, title: str) -> dict[str, Any]:
        record = {
            "id": task_id,
            "title": title,
            "completed": False,
            "version": 1,
            "deleted": False,
            "updated_at": self._now_iso(),
        }
        return self.apply_record(record)

    def update_task(
        self, task_id: str, title: str | None = None, completed: bool | None = None
    ) -> dict[str, Any] | None:
        current = self.get_task(task_id)
        if not current or current["deleted"]:
            return None
        record = {
            "id": task_id,
            "title": title if title is not None else current["title"],
            "completed": completed if completed is not None else bool(current["completed"]),
            "version": int(current["version"]) + 1,
            "deleted": False,
            "updated_at": self._now_iso(),
        }
        return self.apply_record(record)

    def delete_task(self, task_id: str) -> dict[str, Any] | None:
        current = self.get_task(task_id)
        if not current:
            return None
        record = {
            "id": task_id,
            "title": current["title"],
            "completed": bool(current["completed"]),
            "version": int(current["version"]) + 1,
            "deleted": True,
            "updated_at": self._now_iso(),
        }
        return self.apply_record(record)
