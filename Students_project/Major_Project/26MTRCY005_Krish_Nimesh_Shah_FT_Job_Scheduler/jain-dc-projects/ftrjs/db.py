import sqlite3, time, json
from pathlib import Path
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(
 job_id TEXT PRIMARY KEY, start INTEGER NOT NULL, end INTEGER NOT NULL,
 state TEXT NOT NULL, checkpoint INTEGER NOT NULL DEFAULT 0,
 checkpoint_sum INTEGER NOT NULL DEFAULT 0, worker_id TEXT,
 lease_until REAL NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
 epoch INTEGER NOT NULL DEFAULT 0, result INTEGER, error TEXT,
 created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS workers(
 worker_id TEXT PRIMARY KEY, host TEXT NOT NULL, port INTEGER NOT NULL,
 pid INTEGER, status TEXT NOT NULL, last_seen REAL NOT NULL,
 completed_jobs INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS commits(
 job_id TEXT PRIMARY KEY, result INTEGER NOT NULL, epoch INTEGER NOT NULL,
 committed_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS events(
 id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL,
 kind TEXT NOT NULL, message TEXT NOT NULL
);
"""

class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as c:
            c.executescript(SCHEMA)
            defaults = {"leader_id":"", "epoch":"0", "lease_until":"0"}
            for k,v in defaults.items():
                c.execute("INSERT OR IGNORE INTO meta(key,value) VALUES(?,?)", (k,v))

    @contextmanager
    def connect(self):
        """Yield a configured SQLite connection and always close it.

        sqlite3.Connection's own context manager manages transactions; it does
        not close the connection. Wrapping it here prevents leaked handles,
        especially on Windows where open handles prevent temp DB deletion.
        """
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA busy_timeout=10000")
            yield c
        finally:
            c.close()

    def event(self, kind, message):
        with self.connect() as c:
            c.execute("INSERT INTO events(at,kind,message) VALUES(?,?,?)",(time.time(),kind,message))

    def leadership(self, node_id, lease_seconds):
        now=time.time()
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            m={r['key']:r['value'] for r in c.execute("SELECT key,value FROM meta")}
            leader=m['leader_id']; until=float(m['lease_until']); epoch=int(m['epoch'])
            if leader == node_id or until < now or not leader:
                if leader != node_id:
                    epoch += 1
                    c.execute("UPDATE meta SET value=? WHERE key='epoch'",(str(epoch),))
                    c.execute("UPDATE meta SET value=? WHERE key='leader_id'",(node_id,))
                    c.execute("INSERT INTO events(at,kind,message) VALUES(?,?,?)",(now,"LEADER",f"{node_id} acquired leadership at epoch {epoch}"))
                c.execute("UPDATE meta SET value=? WHERE key='lease_until'",(str(now+lease_seconds),))
                c.commit()
                return True, epoch
            c.commit()
            return False, epoch

    def current_leader(self):
        with self.connect() as c:
            m={r['key']:r['value'] for r in c.execute("SELECT key,value FROM meta")}
        return m['leader_id'], int(m['epoch']), float(m['lease_until'])

    def create_job(self, start, end, job_id):
        now=time.time()
        with self.connect() as c:
            c.execute("INSERT INTO jobs(job_id,start,end,state,created_at,updated_at) VALUES(?,?,?,'PENDING',?,?)",(job_id,start,end,now,now))
        self.event("JOB",f"Job {job_id} submitted")

    def claim_job(self, worker_id, epoch, lease_seconds):
        now=time.time()
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            m={r['key']:r['value'] for r in c.execute("SELECT key,value FROM meta")}
            if m['leader_id']=='' or int(m['epoch'])!=epoch or float(m['lease_until'])<now:
                c.rollback(); return None
            row=c.execute("SELECT * FROM jobs WHERE state='PENDING' OR (state='RUNNING' AND lease_until<?) ORDER BY created_at LIMIT 1",(now,)).fetchone()
            if not row:
                c.commit(); return None
            c.execute("UPDATE jobs SET state='RUNNING',worker_id=?,lease_until=?,attempts=attempts+1,epoch=?,updated_at=? WHERE job_id=?",(worker_id,now+lease_seconds,epoch,now,row['job_id']))
            c.commit()
            return dict(row)

    def checkpoint(self, job_id, worker_id, epoch, cursor, total):
        now=time.time()
        with self.connect() as c:
            cur=c.execute("UPDATE jobs SET checkpoint=?,checkpoint_sum=?,lease_until=?,updated_at=? WHERE job_id=? AND worker_id=? AND epoch=? AND state='RUNNING'",(cursor,total,now+6,now,job_id,worker_id,epoch))
            return cur.rowcount == 1

    def complete(self, job_id, worker_id, epoch, result):
        now=time.time()
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            m={r['key']:r['value'] for r in c.execute("SELECT key,value FROM meta")}
            if int(m['epoch']) != epoch or m['leader_id']=='' or float(m['lease_until'])<now:
                c.rollback(); return False,"STALE_EPOCH"
            old=c.execute("SELECT result FROM commits WHERE job_id=?",(job_id,)).fetchone()
            if old:
                c.commit(); return True,"DUPLICATE_IGNORED"
            job=c.execute("SELECT state,worker_id,epoch FROM jobs WHERE job_id=?",(job_id,)).fetchone()
            if not job or job['state']!='RUNNING' or job['worker_id']!=worker_id or job['epoch']!=epoch:
                c.rollback(); return False,"JOB_LEASE_LOST"
            c.execute("INSERT INTO commits(job_id,result,epoch,committed_at) VALUES(?,?,?,?)",(job_id,result,epoch,now))
            c.execute("UPDATE jobs SET state='COMPLETED',result=?,lease_until=0,updated_at=? WHERE job_id=?",(result,now,job_id))
            c.execute("INSERT INTO events(at,kind,message) VALUES(?,?,?)",(now,"COMPLETED",f"Job {job_id} committed by {worker_id}"))
            c.commit(); return True,"COMMITTED"

    def heartbeat(self, worker_id, host, port, pid, completed):
        now=time.time()
        with self.connect() as c:
            c.execute("INSERT INTO workers(worker_id,host,port,pid,status,last_seen,completed_jobs) VALUES(?,?,?,?,'ALIVE',?,?) ON CONFLICT(worker_id) DO UPDATE SET host=excluded.host,port=excluded.port,pid=excluded.pid,status='ALIVE',last_seen=excluded.last_seen,completed_jobs=excluded.completed_jobs",(worker_id,host,port,pid,now,completed))

    def snapshot(self):
        with self.connect() as c:
            jobs=[dict(r) for r in c.execute("SELECT * FROM jobs ORDER BY created_at DESC")]
            workers=[dict(r) for r in c.execute("SELECT * FROM workers ORDER BY worker_id")]
            events=[dict(r) for r in c.execute("SELECT * FROM events ORDER BY id DESC LIMIT 30")]
        leader,epoch,until=self.current_leader()
        return {"leader":leader,"epoch":epoch,"lease_until":until,"jobs":jobs,"workers":workers,"events":events}
