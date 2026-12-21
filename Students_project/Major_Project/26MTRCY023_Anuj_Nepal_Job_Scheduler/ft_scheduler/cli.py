import argparse
from collections import Counter
from common import rpc

def call_any(schedulers, msg):
    for h, p in schedulers:
        r = rpc(h, p, msg, timeout=1.5)
        if r and r.get("ok"):
            return r
    return None

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--schedulers", default="127.0.0.1:5000,127.0.0.1:5001")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub_s = sub.add_parser("submit")
    sub_s.add_argument("job_id")
    sub_s.add_argument("start", type=int)
    sub_s.add_argument("end", type=int)

    sub.add_parser("status")
    args = p.parse_args()
    scheds = [(s.split(":")[0], int(s.split(":")[1])) for s in args.schedulers.split(",")]

    if args.cmd == "submit":
        resp = call_any(scheds, {"type": "submit", "job_id": args.job_id, "start_num": args.start, "end_num": args.end})
        print(resp or "Failed to submit job.")
    elif args.cmd == "status":
        resp = call_any(scheds, {"type": "status"})
        if not resp:
            print("No scheduler reachable.")
            return
        print(f"Active Role: {resp['role'].upper()} | Live Workers: {resp['workers']}")
        print(f"{'JOB_ID':<10} {'REP':<4} {'RANGE':<18} {'CHECKPOINT':<12} {'STATE':<13} {'WORKER':<8} {'RESULT'}")
        print("-" * 78)
        by_job = {}
        for j in resp["jobs"]:
            print(f"{j['job_id']:<10} {j['replica_id']:<4} {j['range']:<18} {j['checkpoint']:<12} {j['state']:<13} {str(j['worker']):<8} {j['result']}")
            if j["state"] == "DONE":
                by_job.setdefault(j["job_id"], []).append(j["result"])
        for jid, results in by_job.items():
            if len(results) >= 3:
                maj, votes = Counter(results).most_common(1)[0]
                print(f"  [BYZANTINE MAJORITY] {jid}: accepted={maj} ({votes}/{len(results)} votes)")

if __name__ == "__main__":
    main()