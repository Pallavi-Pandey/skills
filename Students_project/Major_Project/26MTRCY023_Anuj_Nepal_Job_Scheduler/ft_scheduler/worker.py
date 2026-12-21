import argparse
import os
import sys
import threading
import time
from common import HEARTBEAT_INTERVAL, CHECKPOINT_STEP, is_prime, rpc

class Worker:
    def __init__(self, worker_id, schedulers, max_jobs=3, corrupt=False):
        self.worker_id = worker_id
        self.schedulers = schedulers  # list of (host, port)
        self.active_idx = 0
        self.max_jobs = max_jobs      # proactive rejuvenation limit
        self.jobs_done = 0
        self.corrupt = corrupt        # bonus Byzantine fault injection
        self.running = True

    def _send_to_primary(self, msg):
        for offset in range(len(self.schedulers)):
            idx = (self.active_idx + offset) % len(self.schedulers)
            host, port = self.schedulers[idx]
            resp = rpc(host, port, msg, timeout=1.5)
            if resp and resp.get("ok"):
                self.active_idx = idx
                return resp
        return None

    def _heartbeat_loop(self):
        while self.running:
            self._send_to_primary({"type": "heartbeat", "worker_id": self.worker_id})
            time.sleep(HEARTBEAT_INTERVAL)

    def start(self):
        print(f"[WORKER:{self.worker_id}] Started (rejuvenate after {self.max_jobs} jobs, corrupt={self.corrupt})")
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()
        while self.running:
            resp = self._send_to_primary({"type": "get_job", "worker_id": self.worker_id})
            job = resp.get("job") if resp else None
            if not job:
                time.sleep(1.0)
                continue
            self._execute(job)
            self.jobs_done += 1
            if self.jobs_done >= self.max_jobs:
                print(f"[WORKER:{self.worker_id}] Proactive rejuvenation triggered after {self.jobs_done} jobs. Restarting process...")
                os.execv(sys.executable, [sys.executable] + sys.argv)

    def _execute(self, job):
        job_id = job["job_id"]
        rep_id = job["replica_id"]
        curr = job["checkpoint"]
        end = job["end_num"]
        count = job["partial_count"]
        print(f"[WORKER:{self.worker_id}] Executing {job_id} (rep {rep_id}) from {curr} to {end} (partial={count})")

        for n in range(curr, end + 1):
            if is_prime(n):
                count += 1
            if (n - curr + 1) % CHECKPOINT_STEP == 0:
                self._send_to_primary({
                    "type": "checkpoint", "worker_id": self.worker_id,
                    "job_id": job_id, "replica_id": rep_id,
                    "checkpoint": n + 1, "partial_count": count
                })
                time.sleep(0.2)  # slow slightly so faults are observable

        result = count + 999 if self.corrupt else count
        self._send_to_primary({
            "type": "complete", "worker_id": self.worker_id,
            "job_id": job_id, "replica_id": rep_id, "result": result
        })
        print(f"[WORKER:{self.worker_id}] Completed {job_id} (rep {rep_id}) -> result={result}")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--id", required=True)
    p.add_argument("--schedulers", default="127.0.0.1:5000,127.0.0.1:5001")
    p.add_argument("--max-jobs", type=int, default=3)
    p.add_argument("--corrupt", action="store_true")
    args = p.parse_args()
    scheds = [(s.split(":")[0], int(s.split(":")[1])) for s in args.schedulers.split(",")]
    Worker(args.id, scheds, args.max_jobs, args.corrupt).start()