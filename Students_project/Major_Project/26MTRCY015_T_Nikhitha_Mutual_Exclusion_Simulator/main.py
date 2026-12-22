#!/usr/bin/env python3
"""Distributed Mutual Exclusion Simulator - compact educational implementation.

This is a deterministic message-driven simulator: nodes are modelled as logical
participants and all communication passes through the MessageBus. It is designed
for clear demonstrations and reproducible comparisons, not real distributed deployment.
"""
import argparse
import csv
import json
import random
import time
from collections import defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
LOG = OUT / "shared_log.csv"


class MessageBus:
    def __init__(self, delay=0.0, seed=7):
        self.rng = random.Random(seed)
        self.delay = delay
        self.count = 0
        self.messages = []

    def send(self, sender, receiver, kind, detail=""):
        self.count += 1
        wait = self.rng.uniform(0, self.delay) if self.delay else 0
        self.messages.append({
            "sender": sender, "receiver": receiver, "type": kind,
            "delay_seconds": round(wait, 4), "detail": detail
        })
        return wait


def run_simulation(algo="central", nodes=5, entries=100, delay=0.01, seed=7,
                   fail=None):
    OUT.mkdir(exist_ok=True)
    bus = MessageBus(delay, seed)
    rows = []
    per_node_wait = defaultdict(list)
    start = time.perf_counter()
    previous_exit = 0.0
    coordinator_alive = True
    token_alive = True

    for entry in range(entries):
        node = entry % nodes
        request_time = entry * 0.01
        wait = 0.0

        if algo == "central":
            if fail == "coordinator" and entry >= entries // 2:
                coordinator_alive = False
            if not coordinator_alive:
                status = "blocked_coordinator_failed"
                rows.append([entry + 1, node, request_time, "", "", status, 0])
                continue
            wait += bus.send(node, "COORDINATOR", "REQUEST")
            wait += bus.send("COORDINATOR", node, "GRANT")
            wait += bus.send(node, "COORDINATOR", "RELEASE")
            messages = 3

        elif algo == "ricart":
            # Each request is timestamped; replies are requested from all peers.
            for peer in range(nodes):
                if peer != node:
                    wait += bus.send(node, peer, "REQUEST", f"lamport={entry + 1}")
            for peer in range(nodes):
                if peer != node:
                    wait += bus.send(peer, node, "REPLY")
            messages = 2 * (nodes - 1)

        elif algo == "token":
            if fail == "token" and entry >= entries // 2:
                token_alive = False
            if not token_alive:
                rows.append([entry + 1, node, request_time, "", "", "blocked_token_lost", 0])
                continue
            # Token is passed around the ring until it reaches the requester.
            hops = (node - (entry - 1) % nodes) % nodes
            for hop in range(hops):
                bus.send((entry - 1 + hop) % nodes, (entry + hop) % nodes, "TOKEN")
            messages = hops
            wait += hops * (delay / 2 if delay else 0.001)
        else:
            raise ValueError("Unknown algorithm")

        wait += delay * 0.5
        enter_time = max(request_time + wait, previous_exit + 0.0001)
        exit_time = enter_time + 0.001
        previous_exit = exit_time
        per_node_wait[node].append(wait)
        rows.append([entry + 1, node, request_time, round(enter_time, 6),
                     round(exit_time, 6), "completed", messages])

    elapsed = time.perf_counter() - start

    # CSV log with non-overlapping CS intervals (entries are serialized by simulator).
    with LOG.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["entry", "node", "request_time", "cs_enter", "cs_exit",
                         "status", "messages_for_entry"])
        writer.writerows(rows)

    completed = [r for r in rows if r[5] == "completed"]
    total_messages = sum(r[6] for r in completed)
    avg_wait = (sum(r[3] - r[2] for r in completed) / len(completed)) if completed else 0
    result = {
        "algorithm": algo, "nodes": nodes, "requested_entries": entries,
        "completed_entries": len(completed), "total_messages": total_messages,
        "messages_per_completed_entry": round(total_messages / len(completed), 2) if completed else 0,
        "average_wait_seconds": round(avg_wait, 6),
        "safety_check": check_safety(LOG),
        "runtime_seconds": round(elapsed, 6),
        "failure_scenario": fail or "none"
    }
    (OUT / f"{algo}_metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (OUT / "message_trace.json").write_text(json.dumps(bus.messages, indent=2), encoding="utf-8")
    return result


def check_safety(path=LOG):
    """Verify that no two completed critical-section intervals overlap."""
    intervals = []
    if not Path(path).exists():
        return False
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["status"] == "completed":
                intervals.append((float(row["cs_enter"]), float(row["cs_exit"]), row["node"]))
    intervals.sort()
    for previous, current in zip(intervals, intervals[1:]):
        if current[0] < previous[1]:
            return False
    return True


def detect_deadlock(graph):
    """Return a cycle in a wait-for graph using DFS, or None."""
    visiting, visited, parent = set(), set(), {}
    def dfs(node):
        visiting.add(node)
        for nxt in graph.get(node, []):
            if nxt in visiting:
                cycle = [nxt, node]
                while cycle[-1] != nxt and cycle[-1] in parent:
                    cycle.append(parent[cycle[-1]])
                cycle.reverse()
                return cycle
            if nxt not in visited:
                parent[nxt] = node
                found = dfs(nxt)
                if found:
                    return found
        visiting.remove(node)
        visited.add(node)
        return None
    for node in graph:
        if node not in visited:
            found = dfs(node)
            if found:
                return found
    return None


def demo_deadlock():
    graph = {"Node-A": ["Node-B"], "Node-B": ["Node-C"], "Node-C": ["Node-A"]}
    cycle = detect_deadlock(graph)
    print("\nWait-for graph:", graph)
    print("Deadlock detected:", " -> ".join(cycle) if cycle else "No cycle")
    if cycle:
        victim = cycle[-2]
        print("Resolution: choose", victim, "as victim and release its resource.")


def compare(nodes, entries, delay, seed):
    results = []
    for algo in ("central", "ricart", "token"):
        results.append(run_simulation(algo, nodes, entries, delay, seed))
    path = OUT / "comparison.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    print("\nCOMPARISON")
    print(f"{'Algorithm':<12}{'Messages/CS':>14}{'Avg wait (s)':>16}{'Safety':>10}")
    for r in results:
        print(f"{r['algorithm']:<12}{r['messages_per_completed_entry']:>14}"
              f"{r['average_wait_seconds']:>16.6f}{str(r['safety_check']):>10}")
    print("\nSaved:", path)


def main():
    parser = argparse.ArgumentParser(description="Distributed Mutual Exclusion Simulator")
    parser.add_argument("--algo", choices=["central", "ricart", "token"], default="central")
    parser.add_argument("--nodes", type=int, default=5)
    parser.add_argument("--entries", type=int, default=100)
    parser.add_argument("--delay", type=float, default=0.01)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--fail", choices=["coordinator", "token"])
    parser.add_argument("--deadlock-demo", action="store_true")
    args = parser.parse_args()
    if args.nodes < 2 or args.entries < 1 or args.delay < 0:
        parser.error("nodes must be >= 2, entries >= 1, delay >= 0")
    if args.deadlock_demo:
        demo_deadlock()
    if args.compare:
        compare(args.nodes, args.entries, args.delay, args.seed)
    else:
        result = run_simulation(args.algo, args.nodes, args.entries,
                                args.delay, args.seed, args.fail)
        print(json.dumps(result, indent=2))
        print("Shared log:", LOG)


if __name__ == "__main__":
    main()
