import os
import subprocess
import sys
import time
from common import rpc

def wait_for_job_done(scheds, job_id, timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        for h, p in scheds:
            r = rpc(h, p, {"type": "status"}, timeout=1.0)
            if r and r.get("ok"):
                for j in r["jobs"]:
                    if j["job_id"] == job_id and j["state"] == "DONE":
                        return True, time.time() - t0
        time.sleep(0.5)
    return False, timeout

def main():
    for db in ("primary.db", "backup.db"):
        if os.path.exists(db):
            os.remove(db)

    scheds = [("127.0.0.1", 5000), ("127.0.0.1", 5001)]
    procs = []
    try:
        prim = subprocess.Popen([sys.executable, "scheduler.py", "--role", "primary", "--port", "5000", "--peer-port", "5001", "--db", "primary.db"])
        back = subprocess.Popen([sys.executable, "scheduler.py", "--role", "backup", "--port", "5001", "--db", "backup.db"])
        w1 = subprocess.Popen([sys.executable, "worker.py", "--id", "W1"])
        w2 = subprocess.Popen([sys.executable, "worker.py", "--id", "W2"])
        procs = [prim, back, w1, w2]
        time.sleep(1.5)

        results = []

        # Scenario 1: Kill Worker mid-job
        rpc("127.0.0.1", 5000, {"type": "submit", "job_id": "job_wkill", "start_num": 1, "end_num": 150000})
        time.sleep(1.0)
        t_kill = time.time()
        w1.kill()
        ok, elapsed = wait_for_job_done(scheds, "job_wkill", timeout=25)
        results.append(("Worker Crash (W1 killed)", ok, f"{elapsed:.2f}s"))

        # Scenario 2: Kill Primary Scheduler mid-job
        rpc("127.0.0.1", 5000, {"type": "submit", "job_id": "job_pkill", "start_num": 1, "end_num": 150000})
        time.sleep(1.0)
        prim.kill()
        ok2, elapsed2 = wait_for_job_done(scheds, "job_pkill", timeout=25)
        results.append(("Primary Failover (P killed)", ok2, f"{elapsed2:.2f}s"))

        print("\n=== RECOVERY-TIME TABLE ===")
        print(f"{'Fault Scenario':<30} {'Recovered':<12} {'Time to Complete'}")
        print("-" * 62)
        for name, ok, t in results:
            print(f"{name:<30} {str(ok):<12} {t}")
    finally:
        for p in procs:
            p.kill()

if __name__ == "__main__":
    main()