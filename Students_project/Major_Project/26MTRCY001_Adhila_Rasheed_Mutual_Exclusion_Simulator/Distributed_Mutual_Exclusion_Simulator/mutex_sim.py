"""Distributed mutual exclusion simulator.

Examples:
  python3 mutex_sim.py --algo central
  python3 mutex_sim.py --algo ricart
  python3 mutex_sim.py --algo token
  python3 mutex_sim.py --algo all                       # comparison table
  python3 mutex_sim.py --algo central --crash coordinator
  python3 mutex_sim.py --algo token --crash token-holder
  python3 mutex_sim.py --algo central --crash coordinator --no-recovery
  python3 mutex_sim.py --algo none                      # no mutual exclusion

Each node is a separate process. Nodes talk only through messages (network.py).
Results and logs are written to the results/ folder.
"""
import argparse
import multiprocessing as mp
import os
import time

import safety_check
from network import Endpoint
from nodes import coordinator_main, node_main

THEORY = {"central": "3", "ricart": "2(N-1) = {}", "token": "1 to infinity", "none": "0"}


def run(algo, args, quiet=False, label=None):
    n = args.nodes
    tag = (label or algo) + (f"_{args.crash.replace('-', '_')}_crash" if args.crash != "none" else "")
    if args.crash != "none" and not args.recover:
        tag += "_no_recovery"
    os.makedirs(args.out, exist_ok=True)
    cfg = {
        "nodes": n, "quota": args.entries // n, "seed": args.seed,
        "delay_min": args.delay_min / 1000, "delay_max": args.delay_max / 1000,
        "cs_time": args.cs_time / 1000, "think": args.think / 1000,
        "crash": args.crash, "crash_after": args.crash_after, "crash_node": args.crash_node,
        "recover": args.recover,
        "log": os.path.join(args.out, f"{tag}_log.csv"),
        "counter": os.path.join(args.out, f"{tag}_counter.txt"),
    }
    with open(cfg["log"], "w") as f:
        f.write("time,node,event,lamport,detail\n")
    with open(cfg["counter"], "w") as f:
        f.write("0")

    ctx = mp.get_context()
    inboxes = [ctx.Queue() for _ in range(n + 2)]
    shared = {
        "lock": ctx.Lock(), "in_cs": ctx.Value("i", 0), "max_in_cs": ctx.Value("i", 0),
        "violations": ctx.Value("i", 0),
        "algo_msgs": ctx.Array("i", n + 2), "ctrl_msgs": ctx.Array("i", n + 2),
    }
    procs = {}
    if algo == "central":
        procs[0] = ctx.Process(target=coordinator_main, args=(cfg, inboxes, shared), daemon=True)
    for i in range(1, n + 1):
        procs[i] = ctx.Process(target=node_main, args=(algo, cfg, i, inboxes, shared), daemon=True)

    if not quiet:
        print(f"\n=== {algo.upper()}  nodes={n}  entries={cfg['quota'] * n}  "
              f"delay={args.delay_min}-{args.delay_max} ms  seed={args.seed}"
              + (f"  crash={args.crash}" if args.crash != "none" else "") + " ===")
    start = time.time()
    for p in procs.values():
        p.start()

    supervisor = Endpoint(n + 1, inboxes, cfg, shared)
    dead, done, all_done, finished = set(), set(), False, False
    while time.time() - start < args.timeout:
        for pid, p in procs.items():            # failure detector
            if pid not in dead and not p.is_alive():
                dead.add(pid)
                who = "coordinator" if pid == 0 else f"node {pid}"
                print(f"  [failure detector] {who} crashed after {time.time() - start:.2f} s")
                for j in range(1, n + 1):
                    if j not in dead:
                        supervisor.send(j, "CRASHED", counted=False, node=pid)
        msg = supervisor.receive(0.02)
        if msg and msg.type == "DONE":
            done.add(msg.src)
        elif msg and msg.type == "ALL_DONE":
            all_done = True
        live_nodes = set(range(1, n + 1)) - dead
        if live_nodes and done >= live_nodes and (algo != "token" or all_done):
            finished = True
            break
    elapsed = time.time() - start

    for pid, p in procs.items():
        if pid not in dead and p.is_alive():
            supervisor.send(pid, "STOP", counted=False)
    for p in procs.values():
        p.join(timeout=3)
        if p.is_alive():
            p.terminate()

    r = safety_check.analyze(cfg["log"], cfg["counter"])
    r.update(algo=algo, nodes=n, elapsed=elapsed, finished=finished, log=cfg["log"],
             messages=sum(shared["algo_msgs"]), control=sum(shared["ctrl_msgs"]),
             monitor_max=shared["max_in_cs"].value, monitor_violations=shared["violations"].value)
    r["per_entry"] = r["messages"] / r["entries"] if r["entries"] else 0.0
    if not quiet:
        if not finished:
            print(f"  LIVENESS FAILURE: stopped after the {args.timeout:.0f} s time limit, "
                  f"nodes still waiting: {sorted(set(range(1, n + 1)) - done - dead)}")
        print(f"  finished in {elapsed:.2f} s")
        print(f"  messages: {r['messages']} algorithm + {r['control']} control/recovery"
              f"   -> {r['per_entry']:.2f} per CS entry (theory: {THEORY[algo].format(2 * (n - 1))})")
        print(f"  waiting time: average {r['avg_wait_ms']:.2f} ms, max {r['max_wait_ms']:.2f} ms")
        print(f"  live monitor: at most {r['monitor_max']} node(s) in the CS at once")
        safety_check.report(r)
        print(f"  log: {cfg['log']}")
    return r


def compare(args):
    rows = [run(a, args) for a in ("central", "ricart", "token")]
    light = argparse.Namespace(**{**vars(args), "think": args.think * 15})
    rows.append(run("token", light, label="token_light_load"))
    rows[-1]["name"] = f"Token Ring, light load (think up to {light.think:.0f} ms)"
    n = args.nodes
    head = ["Algorithm", "CS entries", "Messages", "Msgs/entry", "Theory",
            "Avg wait (ms)", "Max wait (ms)", "Safety", "Coordinator crash", "Holder crash"]
    fail = {"central": "single point of failure", "ricart": "any crash blocks everyone",
            "token": "token lost, must regenerate"}
    names = {"central": "Centralized", "ricart": "Ricart-Agrawala", "token": "Token Ring"}
    lines = ["| " + " | ".join(head[:8]) + " | Failure weakness |", "|" + "---|" * 9]
    for r in rows:
        lines.append(f"| {r.get('name', names[r['algo']])} | {r['entries']} | {r['messages']} | {r['per_entry']:.2f} | "
                     f"{THEORY[r['algo']].format(2 * (n - 1))} | {r['avg_wait_ms']:.2f} | "
                     f"{r['max_wait_ms']:.2f} | {'holds' if r['safe'] else 'VIOLATED'} | {fail[r['algo']]} |")
    table = "\n".join(lines)
    print(f"\n=== COMPARISON (N = {n}, seed = {args.seed}) ===\n" + table)
    path = os.path.join(args.out, "comparison.md")
    with open(path, "w") as f:
        f.write(f"# Comparison, N = {n}, {rows[0]['entries']} CS entries each, seed {args.seed}\n\n{table}\n")
    print(f"\nsaved to {path}")


def main():
    p = argparse.ArgumentParser(description="Distributed mutual exclusion simulator")
    p.add_argument("--algo", choices=["central", "ricart", "token", "none", "all"], default="all")
    p.add_argument("--nodes", type=int, default=5)
    p.add_argument("--entries", type=int, default=100, help="total CS entries (split across nodes)")
    p.add_argument("--delay-min", type=float, default=1, help="network delay, ms")
    p.add_argument("--delay-max", type=float, default=10, help="network delay, ms")
    p.add_argument("--cs-time", type=float, default=5, help="time inside the CS, ms")
    p.add_argument("--think", type=float, default=20, help="max time between requests, ms")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--crash", choices=["none", "coordinator", "token-holder"], default="none")
    p.add_argument("--crash-after", type=int, default=8,
                   help="coordinator: crash after this many GRANTs; token holder: on this CS entry")
    p.add_argument("--crash-node", type=int, default=3, help="node that crashes with the token")
    p.add_argument("--no-recovery", dest="recover", action="store_false",
                   help="do not recover from the crash (shows what goes wrong)")
    p.add_argument("--timeout", type=float, default=60, help="give up after this many seconds")
    p.add_argument("--out", default="results")
    args = p.parse_args()

    if args.crash == "coordinator" and args.algo != "central":
        p.error("--crash coordinator needs --algo central")
    if args.crash == "token-holder" and args.algo != "token":
        p.error("--crash token-holder needs --algo token")
    if args.algo == "all":
        compare(args)
    else:
        run(args.algo, args)


if __name__ == "__main__":
    main()
