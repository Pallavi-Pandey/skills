import argparse
import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description="Submit sample tasks and print cluster status.")
    parser.add_argument("--coordinator", default="http://127.0.0.1:8000")
    parser.add_argument("--count", type=int, default=10)
    args = parser.parse_args()

    with httpx.Client(base_url=args.coordinator, timeout=10.0) as client:
        for i in range(1, args.count + 1):
            body = {
                "payload": f"audit-node-{i}",
                "idempotency_key": f"demo-job-{i}",
                "max_attempts": 3,
            }
            r = client.post("/tasks", json=body)
            r.raise_for_status()
            print("Submitted:", r.json())

        dup = client.post(
            "/tasks",
            json={"payload": "audit-node-1", "idempotency_key": "demo-job-1", "max_attempts": 3},
        )
        dup.raise_for_status()
        print("Duplicate check:", dup.json())

        status = client.get("/cluster/status")
        status.raise_for_status()
        print("Cluster status:", status.json())


if __name__ == "__main__":
    main()
