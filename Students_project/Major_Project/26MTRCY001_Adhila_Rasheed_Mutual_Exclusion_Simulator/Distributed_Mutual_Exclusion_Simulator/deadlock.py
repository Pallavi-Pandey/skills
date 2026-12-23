"""Wait-for graph deadlock detection with several resources.

Each process needs several single-instance resources and takes them one at a
time. A process that asks for a busy resource waits. The wait-for graph has an
edge P -> Q when P waits for a resource that Q holds. A cycle in this graph is
a deadlock. It is found with a depth-first search (DFS) and resolved by
aborting one process in the cycle (the victim), which frees its resources.

Usage:
  python3 deadlock.py                          # the classic 4-process scenario
  python3 deadlock.py --victim fewest          # choose the victim differently
  python3 deadlock.py --random --procs 6 --resources 4 --seed 7
  python3 deadlock.py --dot results/wfg.dot    # also write the graph for Graphviz
"""
import argparse
import random
from collections import deque

CLASSIC = {            # process: resources, in the order it takes them
    "P1": ["R1", "R2"],
    "P2": ["R2", "R3"],
    "P3": ["R3", "R1"],
    "P4": ["R4", "R2"],
}


class System:
    def __init__(self, plans, victim_rule):
        self.plans = plans
        self.start_ts = {p: i for i, p in enumerate(plans, 1)}  # lower = older
        self.victim_rule = victim_rule
        self.holder = {}                       # resource -> process
        self.waiters = {}                      # resource -> deque of processes
        self.held = {p: [] for p in plans}
        self.waiting_for = {}                  # process -> resource
        self.step = {p: 0 for p in plans}      # index of next resource to take
        self.finished, self.aborts = [], {}

    # -- resources
    def request(self, p, r):
        if self.holder.get(r) is None:
            self.holder[r] = p
            self.held[p].append(r)
            self.step[p] += 1
            print(f"  {p} takes {r}")
        else:
            self.waiters.setdefault(r, deque()).append(p)
            self.waiting_for[p] = r
            print(f"  {p} asks for {r}, held by {self.holder[r]} -> {p} waits")

    def release_all(self, p):
        for r in self.held[p]:
            self.holder[r] = None
            q = self.waiters.get(r)
            if q:
                nxt = q.popleft()
                del self.waiting_for[nxt]
                self.holder[r] = nxt
                self.held[nxt].append(r)
                self.step[nxt] += 1
                print(f"    {r} passes to {nxt}")
            else:
                print(f"    {r} is free")
        self.held[p] = []

    # -- wait-for graph
    def graph(self):
        return {p: [self.holder[r]] for p, r in self.waiting_for.items()}

    def show_graph(self):
        g = self.graph()
        edges = [f"{p} -> {q[0]} (waits for {self.waiting_for[p]})" for p, q in sorted(g.items())]
        print("  wait-for graph: " + ("; ".join(edges) if edges else "no edges"))

    # -- simulation
    def runnable(self):
        return [p for p in self.plans if p not in self.finished and p not in self.waiting_for]

    def tick(self):
        """Each runnable process makes one move. Returns True if anything happened."""
        moved = False
        for p in self.runnable():
            if self.step[p] == len(self.plans[p]):
                print(f"  {p} has all its resources ({', '.join(self.held[p])}), finishes and releases them")
                self.release_all(p)
                self.finished.append(p)
            else:
                self.request(p, self.plans[p][self.step[p]])
            moved = True
        return moved

    def choose_victim(self, cycle):
        if self.victim_rule == "fewest":   # cheapest to undo
            return min(cycle, key=lambda p: (len(self.held[p]), -self.start_ts[p]))
        return max(cycle, key=lambda p: self.start_ts[p])   # youngest

    def abort(self, p):
        print(f"  ABORT {p}: it gives up {', '.join(self.held[p]) or 'nothing'} and restarts")
        r = self.waiting_for.pop(p, None)
        if r:
            self.waiters[r].remove(p)
        self.release_all(p)
        self.step[p] = 0
        self.aborts[p] = self.aborts.get(p, 0) + 1

    def run(self, dot=None):
        rnd = 0
        while len(self.finished) < len(self.plans):
            rnd += 1
            print(f"\nRound {rnd}")
            if self.tick():
                continue
            print("  no process can move")
            self.show_graph()
            cycle = find_cycle(self.graph())
            if not cycle:
                raise RuntimeError("stuck without a cycle")
            print(f"  DEADLOCK DETECTED: {' -> '.join(cycle + [cycle[0]])}")
            if dot:
                write_dot(self.graph(), self.waiting_for, cycle, dot)
                print(f"  graph written to {dot}")
            victim = self.choose_victim(cycle)
            rule = "youngest process" if self.victim_rule == "youngest" else "fewest resources held"
            print(f"  victim: {victim} ({rule})")
            self.abort(victim)
            self.show_graph()
        print(f"\nAll processes finished in this order: {', '.join(self.finished)}")
        print(f"Aborted and restarted: {self.aborts or 'none'}")


def find_cycle(graph):
    """DFS with three colours. Reaching a node that is still on the current
    path (grey) means a back edge, so the path from it is a cycle."""
    WHITE, GREY, BLACK = 0, 1, 2
    colour = {v: WHITE for v in graph}
    for targets in graph.values():
        for t in targets:
            colour.setdefault(t, WHITE)
    path = []

    def dfs(v):
        colour[v] = GREY
        path.append(v)
        for w in graph.get(v, []):
            if colour[w] == GREY:
                return path[path.index(w):]
            if colour[w] == WHITE:
                found = dfs(w)
                if found:
                    return found
        colour[v] = BLACK
        path.pop()
        return None

    for v in sorted(colour):
        if colour[v] == WHITE:
            found = dfs(v)
            if found:
                return found
    return None


def write_dot(graph, waiting_for, cycle, path):
    on_cycle = set(zip(cycle, cycle[1:] + cycle[:1]))
    with open(path, "w") as f:
        f.write("digraph WaitFor {\n  rankdir=LR; node [shape=circle];\n")
        for p, targets in graph.items():
            for q in targets:
                style = ', color=red, penwidth=2' if (p, q) in on_cycle else ''
                f.write(f'  {p} -> {q} [label="{waiting_for[p]}"{style}];\n')
        f.write("}\n")


def random_plans(n_procs, n_res, seed):
    rng = random.Random(seed)
    res = [f"R{i}" for i in range(1, n_res + 1)]
    return {f"P{i}": rng.sample(res, rng.randint(2, min(3, n_res))) for i in range(1, n_procs + 1)}


def main():
    ap = argparse.ArgumentParser(description="Wait-for graph deadlock detector")
    ap.add_argument("--victim", choices=["youngest", "fewest"], default="youngest")
    ap.add_argument("--random", action="store_true", help="random scenario instead of the classic one")
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--resources", type=int, default=4)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--dot", help="write the wait-for graph to this .dot file")
    a = ap.parse_args()
    plans = random_plans(a.procs, a.resources, a.seed) if a.random else CLASSIC
    print("Processes and the resources they need, in order:")
    for p, rs in plans.items():
        print(f"  {p}: {' then '.join(rs)}")
    System(plans, a.victim).run(a.dot)


if __name__ == "__main__":
    main()
