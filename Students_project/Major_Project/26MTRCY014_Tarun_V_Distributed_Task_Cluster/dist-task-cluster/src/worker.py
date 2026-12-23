import argparse
import random
import threading
import time

import httpx


def heartbeat_loop(
    client: httpx.Client,
    task_id: str,
    worker_id: str,
    lease_sec: int,
    stop_event: threading.Event,
) -> None:
    interval = max(2.0, lease_sec / 3.0)
    while not stop_event.wait(interval):
        try:
            resp = client.post(
                f"/tasks/{task_id}/heartbeat",
                json={"worker_id": worker_id, "lease_seconds": lease_sec},
            )
            if resp.status_code == 409:
                print(f"[{worker_id}] Lost lease on {task_id[:8]} (409 Conflict)")
                return
        except httpx.HTTPError:
            pass


def run_worker(
    coordinator_url: str,
    worker_id: str,
    lease_sec: int,
    fail_rate: float,
) -> None:
    print(f"[{worker_id}] Connected to {coordinator_url} (lease={lease_sec}s, fail_rate={fail_rate})")
    with httpx.Client(base_url=coordinator_url, timeout=10.0) as client:
        while True:
            try:
                resp = client.post(
                    "/tasks/lease",
                    json={"worker_id": worker_id, "lease_seconds": lease_sec},
                )
                resp.raise_for_status()
                task = resp.json().get("task")
                if not task:
                    time.sleep(1.5)
                    continue

                task_id = task["task_id"]
                payload = task["payload"]
                attempt = task["attempt"]
                print(f"[{worker_id}] Leased {task_id[:8]} (attempt {attempt}): {payload}")

                stop_hb = threading.Event()
                hb_thread = threading.Thread(
                    target=heartbeat_loop,
                    args=(client, task_id, worker_id, lease_sec, stop_hb),
                    daemon=True,
                )
                hb_thread.start()

                # Simulated distributed work
                time.sleep(random.uniform(2.0, 5.0))
                succeeded = random.random() >= fail_rate
                stop_hb.set()

                result_msg = (
                    f"Processed '{payload}' on {worker_id}"
                    if succeeded
                    else f"Simulated failure on {worker_id}"
                )
                comp = client.post(
                    f"/tasks/{task_id}/complete",
                    json={"worker_id": worker_id, "result": result_msg, "success": succeeded},
                )
                if comp.status_code == 409:
                    print(f"[{worker_id}] Skipped completion for {task_id[:8]} (lease expired/reassigned)")
                else:
                    comp.raise_for_status()
                    print(f"[{worker_id}] {'DONE' if succeeded else 'FAIL'} {task_id[:8]}")
            except KeyboardInterrupt:
                print(f"[{worker_id}] Stopping.")
                return
            except httpx.HTTPError as exc:
                print(f"[{worker_id}] Network error: {exc}")
                time.sleep(2.0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--coordinator", default="http://127.0.0.1:8000")
    parser.add_argument("--worker-id", required=True)
    parser.add_argument("--lease-sec", type=int, default=12)
    parser.add_argument("--fail-rate", type=float, default=0.15)
    args = parser.parse_args()
    run_worker(args.coordinator, args.worker_id, args.lease_sec, args.fail_rate)
