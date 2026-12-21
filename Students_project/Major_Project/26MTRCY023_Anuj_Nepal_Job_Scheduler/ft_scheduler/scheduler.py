import argparse
import json
import socket
import sqlite3
import threading
import time
from common import (
    PENDING, RUNNING, CHECKPOINTED, DONE, FAILED,
    WORKER_TIMEOUT, PRIMARY_TIMEOUT, recv_msg, send_msg, rpc
)

MAX_RETRIES = 5


class Scheduler:
    def __init__(self, role, host, port, peer_host, peer_port, db_path, byzantine=False):
        self.role = role  # "primary" or "backup"
        self.host = host
        self.port = port
        self.peer_host = peer_host
        self.peer_port = peer_port
        self.db_path = db_path
        self.byzantine = byzantine
        self.lock = threading.Lock()
        self.workers = {}  # worker_id -> {"last_hb": ts}
        self.last_primary_hb = time.time()
        self.running = True
        self._init_db()

    def _init_db(self):
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                job_id TEXT,
                replica_id INTEGER DEFAULT 0,
                start_num INTEGER,
                end_num INTEGER,
                checkpoint INTEGER,
                partial_count INTEGER DEFAULT 0,
                result INTEGER,
                state TEXT,
                worker_id TEXT,
                retries INTEGER DEFAULT 0,
                updated_at REAL,
                PRIMARY KEY (job_id, replica_id)
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS completions (
                job_id TEXT,
                replica_id INTEGER,
                worker_id TEXT,
                PRIMARY KEY (job_id, replica_id)
            )
        """)
        self.conn.commit()

    def _sync_from_peer(self):
        if not self.peer_port:
            return
        resp = rpc(self.peer_host, self.peer_port, {"type": "dump_state"}, timeout=2.0)
        if not resp or not resp.get("ok"):
            return
        with self.lock:
            for j in resp.get("jobs", []):
                self.conn.execute("""
                    INSERT OR REPLACE INTO jobs (
                        job_id, replica_id, start_num, end_num, checkpoint,
                        partial_count, result, state, worker_id, retries, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, tuple(j))
            for c in resp.get("completions", []):
                self.conn.execute("""
                    INSERT OR IGNORE INTO completions (job_id, replica_id, worker_id)
                    VALUES (?, ?, ?)
                """, tuple(c))
            self.conn.commit()
        print(f"[SCHEDULER:{self.role.upper()}] Synced latest job state from peer {self.peer_host}:{self.peer_port}")

    def start(self):
        self._sync_from_peer()
        print(f"[SCHEDULER:{self.role.upper()}] Listening on {self.host}:{self.port} (DB: {self.db_path}, byzantine={self.byzantine})")
        threading.Thread(target=self._monitor_loop, daemon=True).start()
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(32)
        while self.running:
            try:
                conn, _ = srv.accept()
                threading.Thread(target=self._handle_client, args=(conn,), daemon=True).start()
            except Exception as e:
                print(f"[SCHEDULER:{self.role.upper()}] Accept error: {e}")

    def _handle_client(self, conn):
        try:
            f = conn.makefile("rb")
            msg = recv_msg(f)
            if not msg:
                return
            resp = self._dispatch_msg(msg)
            send_msg(conn, resp)
        except Exception as e:
            try:
                send_msg(conn, {"ok": False, "error": str(e)})
            except Exception:
                pass
        finally:
            conn.close()

    def _replicate_to_backup(self, action, payload):
        if self.role != "primary" or not self.peer_port:
            return
        rpc(self.peer_host, self.peer_port, {"type": "replicate", "action": action, "payload": payload}, timeout=1.0)

    def _dispatch_msg(self, msg):
        mtype = msg.get("type")

        if mtype == "ping":
            return {"ok": True, "role": self.role}

        if mtype == "dump_state":
            with self.lock:
                jobs = self.conn.execute("""
                    SELECT job_id, replica_id, start_num, end_num, checkpoint,
                           partial_count, result, state, worker_id, retries, updated_at
                    FROM jobs
                """).fetchall()
                comps = self.conn.execute("""
                    SELECT job_id, replica_id, worker_id FROM completions
                """).fetchall()
            return {"ok": True, "jobs": jobs, "completions": comps}

        if mtype == "primary_hb":
            with self.lock:
                self.last_primary_hb = time.time()
            return {"ok": True}

        if mtype == "replicate":
            with self.lock:
                self.last_primary_hb = time.time()
                self._apply_replication(msg["action"], msg["payload"])
            return {"ok": True}

        if mtype == "submit":
            if self.role != "primary":
                return {"ok": False, "error": "not_primary"}
            job_id = msg["job_id"]
            start_num = int(msg["start_num"])
            end_num = int(msg["end_num"])
            replicas = [0, 1, 2] if self.byzantine else [0]
            now = time.time()
            with self.lock:
                for r in replicas:
                    self.conn.execute("""
                        INSERT OR IGNORE INTO jobs (
                            job_id, replica_id, start_num, end_num,
                            checkpoint, partial_count, state, retries, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, 0, ?, 0, ?)
                    """, (job_id, r, start_num, end_num, start_num, PENDING, now))
                self.conn.commit()
            self._replicate_to_backup("submit", {
                "job_id": job_id,
                "start_num": start_num,
                "end_num": end_num,
                "replicas": replicas,
                "ts": now,
            })
            return {"ok": True, "job_id": job_id, "replicas": len(replicas)}

        if mtype == "heartbeat":
            wid = msg["worker_id"]
            with self.lock:
                self.workers[wid] = {"last_hb": time.time()}
            return {"ok": True}

        if mtype == "get_job":
            if self.role != "primary":
                return {"ok": False, "error": "not_primary"}
            wid = msg["worker_id"]
            with self.lock:
                self.workers[wid] = {"last_hb": time.time()}
                cur = self.conn.execute("""
                    SELECT job_id, replica_id, start_num, end_num, checkpoint, partial_count
                    FROM jobs
                    WHERE state IN (?, ?)
                    ORDER BY updated_at ASC LIMIT 1
                """, (PENDING, CHECKPOINTED))
                row = cur.fetchone()
                if not row:
                    return {"ok": True, "job": None}
                job_id, rep_id, s, e, cp, pcount = row
                now = time.time()
                self.conn.execute("""
                    UPDATE jobs SET state=?, worker_id=?, updated_at=?
                    WHERE job_id=? AND replica_id=?
                """, (RUNNING, wid, now, job_id, rep_id))
                self.conn.commit()
            self._replicate_to_backup("assign", {
                "job_id": job_id,
                "replica_id": rep_id,
                "worker_id": wid,
                "ts": now,
            })
            return {
                "ok": True,
                "job": {
                    "job_id": job_id,
                    "replica_id": rep_id,
                    "start_num": s,
                    "end_num": e,
                    "checkpoint": cp,
                    "partial_count": pcount,
                },
            }

        if mtype == "checkpoint":
            if self.role != "primary":
                return {"ok": False, "error": "not_primary"}
            job_id, rep_id = msg["job_id"], msg["replica_id"]
            cp, pcount, wid = msg["checkpoint"], msg["partial_count"], msg["worker_id"]
            now = time.time()
            with self.lock:
                self.workers[wid] = {"last_hb": now}
                self.conn.execute("""
                    UPDATE jobs SET checkpoint=?, partial_count=?, updated_at=?
                    WHERE job_id=? AND replica_id=? AND state=?
                """, (cp, pcount, now, job_id, rep_id, RUNNING))
                self.conn.commit()
            self._replicate_to_backup("checkpoint", {
                "job_id": job_id,
                "replica_id": rep_id,
                "checkpoint": cp,
                "partial_count": pcount,
                "ts": now,
            })
            return {"ok": True}

        if mtype == "complete":
            if self.role != "primary":
                return {"ok": False, "error": "not_primary"}
            job_id, rep_id = msg["job_id"], msg["replica_id"]
            result, wid = msg["result"], msg["worker_id"]
            now = time.time()
            with self.lock:
                # Idempotency check
                cur = self.conn.execute(
                    "SELECT 1 FROM completions WHERE job_id=? AND replica_id=?",
                    (job_id, rep_id),
                )
                if cur.fetchone():
                    print(f"[SCHEDULER] Duplicate completion ignored for {job_id} (replica {rep_id}) from {wid}")
                    return {"ok": True, "duplicate": True}
                self.conn.execute(
                    "INSERT INTO completions (job_id, replica_id, worker_id) VALUES (?, ?, ?)",
                    (job_id, rep_id, wid),
                )
                self.conn.execute("""
                    UPDATE jobs SET state=?, result=?, checkpoint=end_num, updated_at=?
                    WHERE job_id=? AND replica_id=?
                """, (DONE, result, now, job_id, rep_id))
                self.conn.commit()
            self._replicate_to_backup("complete", {
                "job_id": job_id,
                "replica_id": rep_id,
                "result": result,
                "worker_id": wid,
                "ts": now,
            })
            print(f"[SCHEDULER] Job {job_id} (replica {rep_id}) DONE by {wid} -> result={result}")
            return {"ok": True, "duplicate": False}

        if mtype == "status":
            with self.lock:
                cur = self.conn.execute("""
                    SELECT job_id, replica_id, start_num, end_num, checkpoint, result, state, worker_id, retries
                    FROM jobs ORDER BY job_id, replica_id
                """)
                rows = cur.fetchall()
            jobs = []
            for r in rows:
                jobs.append({
                    "job_id": r[0],
                    "replica_id": r[1],
                    "range": f"{r[2]}..{r[3]}",
                    "checkpoint": r[4],
                    "result": r[5],
                    "state": r[6],
                    "worker": r[7],
                    "retries": r[8],
                })
            return {"ok": True, "role": self.role, "jobs": jobs, "workers": list(self.workers.keys())}

        return {"ok": False, "error": f"unknown_type:{mtype}"}

    def _apply_replication(self, action, p):
        if action == "submit":
            for r in p["replicas"]:
                self.conn.execute("""
                    INSERT OR IGNORE INTO jobs (
                        job_id, replica_id, start_num, end_num,
                        checkpoint, partial_count, state, retries, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, 0, ?, 0, ?)
                """, (p["job_id"], r, p["start_num"], p["end_num"], p["start_num"], PENDING, p["ts"]))
        elif action == "assign":
            self.conn.execute(
                "UPDATE jobs SET state=?, worker_id=?, updated_at=? WHERE job_id=? AND replica_id=?",
                (RUNNING, p["worker_id"], p["ts"], p["job_id"], p["replica_id"]),
            )
        elif action == "checkpoint":
            self.conn.execute(
                "UPDATE jobs SET checkpoint=?, partial_count=?, updated_at=? WHERE job_id=? AND replica_id=?",
                (p["checkpoint"], p["partial_count"], p["ts"], p["job_id"], p["replica_id"]),
            )
        elif action == "state_change":
            self.conn.execute(
                "UPDATE jobs SET state=?, worker_id=NULL, retries=?, updated_at=? WHERE job_id=? AND replica_id=?",
                (p["state"], p["retries"], p["ts"], p["job_id"], p["replica_id"]),
            )
        elif action == "complete":
            self.conn.execute(
                "INSERT OR IGNORE INTO completions (job_id, replica_id, worker_id) VALUES (?, ?, ?)",
                (p["job_id"], p["replica_id"], p["worker_id"]),
            )
            self.conn.execute(
                "UPDATE jobs SET state=?, result=?, checkpoint=end_num, updated_at=? WHERE job_id=? AND replica_id=?",
                (DONE, p["result"], p["ts"], p["job_id"], p["replica_id"]),
            )
        self.conn.commit()

    def _monitor_loop(self):
        while self.running:
            time.sleep(1.0)
            now = time.time()
            if self.role == "primary":
                # 1. Send heartbeat to backup
                if self.peer_port:
                    rpc(self.peer_host, self.peer_port, {"type": "primary_hb"}, timeout=0.8)
                # 2. Check dead workers (crash fault detection)
                replicated_updates = []
                with self.lock:
                    dead = [w for w, info in self.workers.items() if now - info["last_hb"] > WORKER_TIMEOUT]
                    for wid in dead:
                        print(f"[SCHEDULER:PRIMARY] Worker {wid} missed 3 heartbeats -> MARKED DEAD.")
                        del self.workers[wid]
                        cur = self.conn.execute("""
                            SELECT job_id, replica_id, retries FROM jobs
                            WHERE state=? AND worker_id=?
                        """, (RUNNING, wid))
                        for job_id, rep_id, retries in cur.fetchall():
                            new_retries = (retries or 0) + 1
                            if new_retries >= MAX_RETRIES:
                                new_state = FAILED
                                print(f"[SCHEDULER:PRIMARY] Job {job_id} (rep {rep_id}) exceeded {MAX_RETRIES} retries -> FAILED!")
                            else:
                                new_state = CHECKPOINTED
                                print(f"[SCHEDULER:PRIMARY] Migrating {job_id} (rep {rep_id}) from checkpoint (retry {new_retries}/{MAX_RETRIES})")
                            self.conn.execute("""
                                UPDATE jobs SET state=?, worker_id=NULL, retries=?, updated_at=?
                                WHERE job_id=? AND replica_id=?
                            """, (new_state, new_retries, now, job_id, rep_id))
                            replicated_updates.append({
                                "job_id": job_id,
                                "replica_id": rep_id,
                                "state": new_state,
                                "retries": new_retries,
                                "ts": now,
                            })
                        self.conn.commit()
                for upd in replicated_updates:
                    self._replicate_to_backup("state_change", upd)
            else:
                # Backup monitors primary
                if now - self.last_primary_hb > PRIMARY_TIMEOUT:
                    print(f"[SCHEDULER:BACKUP] Primary silent for >{PRIMARY_TIMEOUT}s -> PROMOTING TO PRIMARY!")
                    with self.lock:
                        self.role = "primary"
                        self.peer_port = None
                        self.conn.execute(
                            "UPDATE jobs SET state=?, worker_id=NULL, updated_at=? WHERE state=?",
                            (CHECKPOINTED, now, RUNNING),
                        )
                        self.conn.commit()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--role", choices=["primary", "backup"], required=True)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--peer-host", default="127.0.0.1")
    p.add_argument("--peer-port", type=int, default=0)
    p.add_argument("--db", required=True)
    p.add_argument("--byzantine", action="store_true")
    args = p.parse_args()
    Scheduler(args.role, args.host, args.port, args.peer_host, args.peer_port, args.db, args.byzantine).start()