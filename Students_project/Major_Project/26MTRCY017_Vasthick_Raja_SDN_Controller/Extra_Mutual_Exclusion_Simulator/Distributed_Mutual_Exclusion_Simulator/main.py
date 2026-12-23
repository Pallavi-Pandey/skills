"""Distributed Mutual Exclusion Simulator.

Processes share no memory and interact only through messages. A discrete event
loop delivers messages with random delay, keeping each channel FIFO (Lamport's
algorithm requires FIFO channels).
"""
import argparse
import heapq
import itertools
import random

CS_TIME = 3.0  # time spent inside the critical section


class Simulator:
    def __init__(self, algorithm, n=5, rounds=2, seed=1, verbose=False):
        if n < 2 or rounds < 1:
            raise ValueError("need at least 2 processes and 1 round")
        self.rng = random.Random(seed)
        self.verbose = verbose
        self.now = 0.0
        self.events = []
        self.order = itertools.count()
        self.channel_last = {}
        self.messages = 0
        self.holder = None
        self.entries = []  # process ids in the order they entered
        self.waits = []
        self.asked_at = {}
        self.remaining = {i: rounds for i in range(n)}
        self.total = n * rounds
        self.nodes = ALGORITHMS[algorithm].build(self, n)
        for i in range(n):
            self.schedule(self.rng.uniform(0, 10), self.request, i)

    def log(self, text):
        if self.verbose:
            print(f"t={self.now:7.2f}  {text}")

    def schedule(self, delay, action, *args):
        heapq.heappush(self.events, (self.now + delay, next(self.order), action, args))

    def send(self, src, dst, kind, data=None):
        self.messages += 1
        arrive = self.now + self.rng.uniform(0.5, 2.0)
        arrive = max(arrive, self.channel_last.get((src, dst), 0) + 1e-6)
        self.channel_last[(src, dst)] = arrive
        self.log(f"P{src} -> {'C' if dst == 'C' else f'P{dst}'}: {kind}")
        heapq.heappush(self.events,
                       (arrive, next(self.order), self.nodes[dst].receive, (src, kind, data)))

    def request(self, i):
        self.asked_at[i] = self.now
        self.log(f"P{i} wants the critical section")
        self.nodes[i].request()

    def enter(self, i):
        if self.holder is not None:
            raise RuntimeError(f"SAFETY VIOLATION: P{i} and P{self.holder} both inside")
        self.holder = i
        self.entries.append(i)
        self.waits.append(self.now - self.asked_at[i])
        self.log(f">>> P{i} ENTERS the critical section")
        self.schedule(CS_TIME, self.leave, i)

    def leave(self, i):
        self.holder = None
        self.log(f"<<< P{i} LEAVES the critical section")
        self.nodes[i].release()
        self.remaining[i] -= 1
        if self.remaining[i]:
            self.schedule(self.rng.uniform(1, 10), self.request, i)

    def finished(self):
        return len(self.entries) == self.total and self.holder is None

    def run(self):
        while self.events:
            self.now, _, action, args = heapq.heappop(self.events)
            action(*args)
        if not self.finished():
            raise RuntimeError("LIVENESS VIOLATION: some requests were never served")
        return {
            "entries": len(self.entries),
            "messages": self.messages,
            "per_entry": self.messages / len(self.entries),
            "avg_wait": sum(self.waits) / len(self.waits),
        }


class Node:
    def __init__(self, sim, pid, n):
        self.sim, self.pid, self.n = sim, pid, n
        self.peers = [p for p in range(n) if p != pid]
        self.clock = 0

    @classmethod
    def build(cls, sim, n):
        return {i: cls(sim, i, n) for i in range(n)}

    def send(self, dst, kind, data=None):
        self.sim.send(self.pid, dst, kind, data)


class Coordinator:
    def __init__(self, sim):
        self.sim, self.queue, self.busy = sim, [], False

    def receive(self, src, kind, _data):
        if kind == "REQUEST":
            self.queue.append(src)
        else:  # RELEASE
            self.busy = False
        if not self.busy and self.queue:
            self.busy = True
            self.sim.send("C", self.queue.pop(0), "GRANT")


class Centralized(Node):
    """A coordinator grants the critical section: 3 messages per entry."""

    @classmethod
    def build(cls, sim, n):
        nodes = super().build(sim, n)
        nodes["C"] = Coordinator(sim)
        return nodes

    def request(self):
        self.send("C", "REQUEST")

    def release(self):
        self.send("C", "RELEASE")

    def receive(self, _src, _kind, _data):
        self.sim.enter(self.pid)


class Lamport(Node):
    """Replicated request queue ordered by (timestamp, pid): 3(N-1) messages."""

    def __init__(self, *args):
        super().__init__(*args)
        self.queue = {}  # pid -> request timestamp
        self.replies = set()
        self.waiting = False

    def request(self):
        self.clock += 1
        self.queue[self.pid] = self.clock
        self.replies.clear()
        self.waiting = True
        for p in self.peers:
            self.send(p, "REQUEST", self.clock)

    def release(self):
        self.clock += 1
        del self.queue[self.pid]
        for p in self.peers:
            self.send(p, "RELEASE", self.clock)

    def receive(self, src, kind, ts):
        self.clock = max(self.clock, ts) + 1
        if kind == "REQUEST":
            self.queue[src] = ts
            self.send(src, "REPLY", self.clock)
        elif kind == "REPLY":
            self.replies.add(src)
        else:  # RELEASE
            del self.queue[src]
        first = min(self.queue.items(), key=lambda x: (x[1], x[0]), default=(None, 0))[0]
        if self.waiting and len(self.replies) == self.n - 1 and first == self.pid:
            self.waiting = False
            self.sim.enter(self.pid)


class RicartAgrawala(Node):
    """Replies are deferred by higher priority processes: 2(N-1) messages."""

    def __init__(self, *args):
        super().__init__(*args)
        self.stamp = None  # timestamp of own active request
        self.replies = 0
        self.deferred = []

    def request(self):
        self.clock += 1
        self.stamp = self.clock
        self.replies = 0
        for p in self.peers:
            self.send(p, "REQUEST", self.stamp)

    def release(self):
        self.stamp = None
        for p in self.deferred:
            self.send(p, "REPLY", self.clock)
        self.deferred.clear()

    def receive(self, src, kind, ts):
        self.clock = max(self.clock, ts) + 1
        if kind == "REQUEST":
            if self.stamp is not None and (self.stamp, self.pid) < (ts, src):
                self.deferred.append(src)
            else:
                self.send(src, "REPLY", self.clock)
        else:  # REPLY
            self.replies += 1
            if self.replies == self.n - 1:
                self.sim.enter(self.pid)


class TokenRing(Node):
    """Only the token holder may enter; the token moves around a logical ring."""

    def __init__(self, *args):
        super().__init__(*args)
        self.wants = False

    @classmethod
    def build(cls, sim, n):
        nodes = super().build(sim, n)
        sim.schedule(0, nodes[0].receive, None, "TOKEN", None)
        return nodes

    def request(self):
        self.wants = True

    def release(self):
        self.pass_token()

    def pass_token(self):
        # Stop circulating once all work is done, so the simulation can end.
        if len(self.sim.entries) < self.sim.total:
            self.send((self.pid + 1) % self.n, "TOKEN")

    def receive(self, _src, _kind, _data):
        if self.wants:
            self.wants = False
            self.sim.enter(self.pid)
        else:
            self.pass_token()


ALGORITHMS = {
    "centralized": Centralized,
    "lamport": Lamport,
    "ricart": RicartAgrawala,
    "token": TokenRing,
}


def main():
    ap = argparse.ArgumentParser(description="Distributed mutual exclusion simulator")
    ap.add_argument("-a", "--algorithm", choices=[*ALGORITHMS, "all"], default="all")
    ap.add_argument("-n", "--processes", type=int, default=5)
    ap.add_argument("-r", "--rounds", type=int, default=2, help="entries per process")
    ap.add_argument("-s", "--seed", type=int, default=1)
    ap.add_argument("-q", "--quiet", action="store_true", help="hide the event log")
    args = ap.parse_args()
    if args.processes < 2 or args.rounds < 1:
        ap.error("need at least 2 processes and 1 round")

    names = list(ALGORITHMS) if args.algorithm == "all" else [args.algorithm]
    results = {}
    for name in names:
        verbose = not args.quiet and args.algorithm != "all"
        sim = Simulator(name, args.processes, args.rounds, args.seed, verbose)
        results[name] = sim.run()

    print(f"\n{'Algorithm':<13}{'Entries':>8}{'Messages':>10}{'Msg/entry':>11}{'Avg wait':>10}")
    for name, r in results.items():
        print(f"{name:<13}{r['entries']:>8}{r['messages']:>10}"
              f"{r['per_entry']:>11.2f}{r['avg_wait']:>10.2f}")
    print("Safety and liveness checks passed.")


if __name__ == "__main__":
    main()
