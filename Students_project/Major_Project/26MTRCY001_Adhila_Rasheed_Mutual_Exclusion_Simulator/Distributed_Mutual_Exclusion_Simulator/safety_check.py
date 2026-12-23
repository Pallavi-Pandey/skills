"""Check a shared log for safety and liveness.

Usage: python3 safety_check.py results/central_log.csv [results/central_counter.txt]

Log format, one line per event:  wall_time,node,event,lamport,detail

Safety is checked three ways:
  1. Timestamps: the [ENTER, EXIT] intervals of different nodes never overlap.
  2. File order: scanning the log top to bottom, at most one node is ever
     between ENTER and EXIT. Appends are ordered by the operating system, so
     this does not depend on the clocks at all.
  3. Lamport order: each ENTER has a larger Lamport timestamp than the EXIT
     before it, so every critical section causally follows the previous one.
A crash inside the CS ends that node's interval at the CRASH line.
"""
import sys
from collections import defaultdict


def read_log(path):
    events = []
    with open(path) as f:
        for line_no, line in enumerate(f, 1):
            parts = line.rstrip("\n").split(",", 4)
            if len(parts) < 4 or parts[0] == "time":
                continue
            events.append({"line": line_no, "time": float(parts[0]), "node": int(parts[1]),
                           "event": parts[2], "lamport": int(parts[3]),
                           "detail": parts[4] if len(parts) > 4 else ""})
    return events


def analyze(path, counter_path=None):
    events = read_log(path)
    intervals, open_cs, waits = [], {}, []
    requests, entries = defaultdict(int), defaultdict(int)
    crashed, order_violations, lamport_violations = set(), [], []
    inside, last_exit_lamport = set(), None

    for e in events:
        n, ev = e["node"], e["event"]
        if ev == "REQUEST":
            requests[n] += 1
        elif ev == "ENTER":
            entries[n] += 1
            waits.append(float(e["detail"].split("=")[1]))
            open_cs[n] = e
            if inside:
                order_violations.append((e["line"], n, sorted(inside)))
            if last_exit_lamport is not None and e["lamport"] <= last_exit_lamport:
                lamport_violations.append((e["line"], n))
            inside.add(n)
        elif ev in ("EXIT", "CRASH"):
            if ev == "CRASH":
                crashed.add(n)
            if n in open_cs:
                start = open_cs.pop(n)
                intervals.append((start["time"], e["time"], n, start["line"]))
                inside.discard(n)
                last_exit_lamport = e["lamport"]

    intervals.sort()
    overlaps, latest_end, latest = [], None, None
    for start, end, n, line in intervals:
        if latest_end is not None and start < latest_end and n != latest[2]:
            overlaps.append((latest, (start, end, n, line)))
        if latest_end is None or end > latest_end:
            latest_end, latest = end, (start, end, n, line)

    exits = sum(1 for e in events if e["event"] == "EXIT")
    counter = None
    if counter_path:
        with open(counter_path) as f:
            counter = int(f.read().strip() or 0)

    unserved = {n: requests[n] - entries[n] for n in requests
                if requests[n] > entries[n] and n not in crashed}
    return {
        "events": len(events), "entries": sum(entries.values()), "exits": exits,
        "per_node": dict(sorted(entries.items())), "crashed": sorted(crashed),
        "overlaps": overlaps, "order_violations": order_violations,
        "lamport_violations": lamport_violations, "unserved": unserved,
        "avg_wait_ms": sum(waits) / len(waits) if waits else 0.0,
        "max_wait_ms": max(waits) if waits else 0.0,
        "counter": counter,
        "safe": not overlaps and not order_violations and (counter is None or counter == exits),
    }


def report(r):
    ok = lambda b: "PASS" if b else "FAIL"
    print(f"  CS entries: {r['entries']}   per node: {r['per_node']}")
    if r["crashed"]:
        print(f"  crashed processes: {r['crashed']}")
    print(f"  [{ok(not r['overlaps'])}] timestamps: no two CS intervals overlap"
          + (f"  ({len(r['overlaps'])} overlaps)" if r["overlaps"] else ""))
    for a, b in r["overlaps"][:3]:
        print(f"         node {a[2]} in CS {a[0]:.6f}-{a[1]:.6f} overlaps node {b[2]} from {b[0]:.6f}")
    print(f"  [{ok(not r['order_violations'])}] file order: never two nodes between ENTER and EXIT"
          + (f"  ({len(r['order_violations'])} cases)" if r["order_violations"] else ""))
    print(f"  [{ok(not r['lamport_violations'])}] Lamport order: every ENTER is after the previous EXIT")
    if r["counter"] is not None:
        print(f"  [{ok(r['counter'] == r['exits'])}] shared counter = {r['counter']}, completed entries = {r['exits']}"
              + ("" if r["counter"] == r["exits"] else "  (updates were lost)"))
    print(f"  [{ok(not r['unserved'])}] liveness: every request was granted"
          + (f"  (still waiting: {r['unserved']})" if r["unserved"] else ""))
    print(f"  SAFETY: {'HOLDS' if r['safe'] else 'VIOLATED'}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    report(analyze(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
