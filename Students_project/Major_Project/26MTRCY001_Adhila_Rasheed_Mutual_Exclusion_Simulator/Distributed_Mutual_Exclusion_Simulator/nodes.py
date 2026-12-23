"""The nodes and the three mutual exclusion algorithms.

Process addresses:
    0          the coordinator (centralized algorithm only)
    1 .. N     the nodes that use the critical section (CS)
    N + 1      the supervisor (the main program)

Every node repeats: think, request the CS, enter, update the shared resource,
exit. The shared resource is a counter file that is updated with a slow,
unprotected read-modify-write. If two nodes were ever inside the CS together,
an update would be lost and the final counter would be too small.
"""
import os
import random
import time
from collections import deque

from network import Endpoint

IDLE, WANTED, HELD = "IDLE", "WANTED", "HELD"


# ---------------------------------------------------------------- shared log

def log_line(path, node, event, lamport, detail=""):
    """Append one line to the shared log. O_APPEND makes each write atomic,
    so lines from different processes never mix."""
    line = f"{time.time():.6f},{node},{event},{lamport},{detail}\n"
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line.encode())
    finally:
        os.close(fd)


def read_counter(path):
    with open(path) as f:
        return int(f.read().strip() or 0)


def write_counter(path, value):
    with open(path, "w") as f:
        f.write(str(value))


# ---------------------------------------------------------------- base node

class BaseNode:
    def __init__(self, cfg, node_id, inboxes, shared):
        self.cfg = cfg
        self.id = node_id
        self.n = cfg["nodes"]
        self.supervisor = self.n + 1
        self.shared = shared
        self.net = Endpoint(node_id, inboxes, cfg, shared)
        self.rng = random.Random(cfg["seed"] * 7919 + node_id)
        self.clock = 0                        # Lamport clock
        self.state = IDLE
        self.done = 0                         # completed CS entries
        self.quota = cfg["quota"]
        self.live = set(range(1, self.n + 1))
        self.stopped = False
        self.cs_end = None
        self.req_time = None
        self.next_request = time.time() + self.rng.uniform(0, cfg["think"])

    # -- messaging with Lamport timestamps
    def send(self, dst, mtype, counted=True, **data):
        self.clock += 1
        self.net.send(dst, mtype, counted, lamport=self.clock, **data)

    def log(self, event, detail=""):
        log_line(self.cfg["log"], self.id, event, self.clock, detail)

    # -- main loop
    def run(self):
        self.on_start()
        while not self.stopped:
            now = time.time()
            if self.state == IDLE and self.done < self.quota and now >= self.next_request:
                self.request()
            if self.state == HELD and time.time() >= self.cs_end:
                self.release()
            timers = [0.05]
            if self.state == IDLE and self.done < self.quota:
                timers.append(self.next_request - time.time())
            if self.state == HELD:
                timers.append(self.cs_end - time.time())
            msg = self.net.receive(max(0.0, min(timers)))
            if msg:
                self.clock = max(self.clock, msg.data.get("lamport", 0)) + 1
                if msg.type == "STOP":
                    self.stopped = True
                elif msg.type == "CRASHED":
                    self.live.discard(msg.data["node"])
                    self.log("NOTICE", f"node {msg.data['node']} crashed")
                    self.on_crash(msg.data["node"])
                else:
                    self.on_message(msg)

    # -- critical section
    def request(self):
        self.state = WANTED
        self.req_time = time.time()
        self.log("REQUEST")
        self.on_request()

    def enter(self):
        self.state = HELD
        wait_ms = (time.time() - self.req_time) * 1000
        mon = self.shared
        with mon["lock"]:                     # safety monitor (observation only)
            mon["in_cs"].value += 1
            mon["max_in_cs"].value = max(mon["max_in_cs"].value, mon["in_cs"].value)
            if mon["in_cs"].value > 1:
                mon["violations"].value += 1
        self.log("ENTER", f"wait_ms={wait_ms:.3f}")
        self.counter_value = read_counter(self.cfg["counter"])   # start of slow update
        self.cs_end = time.time() + self.cfg["cs_time"]
        c = self.cfg
        if c["crash"] == "token-holder" and self.id == c["crash_node"] and self.done + 1 == c["crash_after"]:
            self.crash()

    def release(self):
        write_counter(self.cfg["counter"], self.counter_value + 1)  # end of slow update
        self.log("EXIT")
        with self.shared["lock"]:
            self.shared["in_cs"].value -= 1
        self.state = IDLE
        self.cs_end = None
        self.done += 1
        self.next_request = time.time() + self.rng.uniform(0, self.cfg["think"])
        self.on_release()
        if self.done == self.quota:
            self.send(self.supervisor, "DONE", counted=False)

    def crash(self):
        """Simulated crash failure: the process stops at once."""
        self.log("CRASH", "inside the CS" if self.state == HELD else "")
        if self.state == HELD:
            with self.shared["lock"]:
                self.shared["in_cs"].value -= 1
        os._exit(3)

    # -- hooks for each algorithm
    def on_start(self): pass
    def on_request(self): pass
    def on_release(self): pass
    def on_message(self, msg): pass
    def on_crash(self, node): pass


# ---------------------------------------------------------------- no algorithm

class UnsafeNode(BaseNode):
    """No mutual exclusion at all. Used to show that the safety checker
    catches overlapping critical sections."""
    def on_request(self):
        self.enter()


# ---------------------------------------------------------------- centralized

class CoordinatorLogic:
    """REQUEST / GRANT / RELEASE with a FIFO queue. Used by the coordinator
    process, and by the node that takes over if the coordinator crashes."""

    def __init__(self, send, epoch, collect_from=()):
        self.send = send
        self.epoch = epoch
        self.holder = None
        self.queue = deque()
        self.grants = 0
        self.collecting = set(collect_from)   # waiting for STATE replies
        self.states = {}
        self.buffer = []

    def handle(self, msg):
        if msg.type == "STATE":
            self.states[msg.src] = msg.data
            self.collecting.discard(msg.src)
            if not self.collecting:
                self._rebuild()
            return
        if self.collecting:                   # recovery not finished yet
            self.buffer.append(msg)
            return
        if msg.data.get("epoch") != self.epoch:
            return                            # message meant for the old coordinator
        if msg.type == "REQUEST":
            if self.holder is None:
                self.grant(msg.src)
            elif msg.src != self.holder and msg.src not in self.queue:
                self.queue.append(msg.src)
        elif msg.type == "RELEASE" and msg.src == self.holder:
            self.holder = None
            if self.queue:
                self.grant(self.queue.popleft())

    def grant(self, node):
        self.holder = node
        self.grants += 1
        self.send(node, "GRANT", epoch=self.epoch)

    def _rebuild(self):
        """Rebuild the lost state from the nodes' answers."""
        held = [n for n, s in self.states.items() if s["state"] == HELD]
        wanted = sorted((s["req_time"], n) for n, s in self.states.items() if s["state"] == WANTED)
        self.holder = held[0] if held else None
        self.queue = deque(n for _, n in wanted)
        for msg in self.buffer:
            self.handle(msg)
        self.buffer = []
        if self.holder is None and self.queue:
            self.grant(self.queue.popleft())


class Coordinator:
    """The coordinator process (address 0)."""

    def __init__(self, cfg, inboxes, shared):
        self.cfg = cfg
        self.net = Endpoint(0, inboxes, cfg, shared)
        self.clock = 0
        self.logic = CoordinatorLogic(self.send, epoch=0)

    def send(self, dst, mtype, counted=True, **data):
        self.clock += 1
        self.net.send(dst, mtype, counted, lamport=self.clock, **data)

    def run(self):
        while True:
            msg = self.net.receive(0.05)
            if msg is None:
                continue
            self.clock = max(self.clock, msg.data.get("lamport", 0)) + 1
            if msg.type == "STOP":
                return
            before = self.logic.grants
            self.logic.handle(msg)
            c = self.cfg
            if c["crash"] == "coordinator" and before < c["crash_after"] <= self.logic.grants:
                log_line(c["log"], 0, "CRASH", self.clock, f"coordinator after {self.logic.grants} grants")
                os._exit(3)


class CentralNode(BaseNode):
    def __init__(self, *args):
        super().__init__(*args)
        self.coord = 0
        self.epoch = 0
        self.takeover = None                  # CoordinatorLogic if this node takes over

    def on_request(self):
        self.send(self.coord, "REQUEST", epoch=self.epoch)

    def on_release(self):
        self.send(self.coord, "RELEASE", epoch=self.epoch)

    def on_message(self, msg):
        t = msg.type
        if t == "GRANT":
            if msg.data["epoch"] == self.epoch and self.state == WANTED:
                self.enter()                  # a late GRANT from a dead coordinator is ignored
        elif t == "STATE_QUERY":
            self.epoch, self.coord = msg.data["epoch"], msg.src
            self.send(msg.src, "STATE", counted=False, state=self.state,
                      req_time=self.req_time or 0, epoch=self.epoch)
        elif self.takeover and t in ("REQUEST", "RELEASE", "STATE"):
            self.takeover.handle(msg)

    def on_crash(self, node):
        if node != self.coord or not self.cfg["recover"]:
            return
        new_coord = min(self.live)            # rule known to every node
        self.coord, self.epoch = new_coord, self.epoch + 1
        if new_coord == self.id:
            self.log("TAKEOVER", f"node {self.id} becomes coordinator, epoch {self.epoch}")
            self.takeover = CoordinatorLogic(self.send, self.epoch, collect_from=self.live)
            for n in sorted(self.live):
                self.send(n, "STATE_QUERY", counted=False, epoch=self.epoch)


# ---------------------------------------------------------------- Ricart-Agrawala

class RicartNode(BaseNode):
    def __init__(self, *args):
        super().__init__(*args)
        self.req_ts = None
        self.waiting_for = set()
        self.deferred = []

    def on_request(self):
        self.clock += 1
        self.req_ts = self.clock              # Lamport timestamp of this request
        self.waiting_for = self.live - {self.id}
        for j in sorted(self.waiting_for):
            self.send(j, "REQUEST", req_ts=self.req_ts)
        if not self.waiting_for:
            self.enter()

    def on_message(self, msg):
        if msg.type == "REQUEST":
            mine = (self.req_ts, self.id)
            theirs = (msg.data["req_ts"], msg.src)
            # Defer if inside the CS, or if our own request is older.
            # Equal timestamps are broken by the lower node id.
            if self.state == HELD or (self.state == WANTED and mine < theirs):
                self.deferred.append(msg.src)
            else:
                self.send(msg.src, "REPLY")
        elif msg.type == "REPLY":
            self.waiting_for.discard(msg.src)
            if self.state == WANTED and not self.waiting_for:
                self.enter()

    def on_release(self):
        for j in self.deferred:
            self.send(j, "REPLY")
        self.deferred = []

    def on_crash(self, node):
        self.waiting_for.discard(node)
        self.deferred = [j for j in self.deferred if j != node]
        if self.state == WANTED and not self.waiting_for:
            self.enter()


# ---------------------------------------------------------------- token ring

class TokenNode(BaseNode):
    def __init__(self, *args):
        super().__init__(*args)
        self.gen = 0                          # token generation, raised on regeneration
        self.token = {"gen": 0, "seq": 0, "done": []} if self.id == 1 else None
        self.last_seq = 0
        self.regen = None
        self.finished_sent = False

    def next_node(self):
        ring = sorted(self.live)
        return ring[(ring.index(self.id) + 1) % len(ring)]

    def pass_token(self):
        tok = self.token
        if set(tok["done"]) >= self.live:     # everyone has finished: keep the token
            if not self.finished_sent:
                self.finished_sent = True
                self.send(self.supervisor, "ALL_DONE", counted=False)
            return
        self.token = None
        tok["seq"] += 1
        self.send(self.next_node(), "TOKEN", **tok)

    def on_start(self):
        if self.token:
            self.pass_token()

    def on_request(self):
        if self.token:
            self.enter()

    def on_release(self):
        if self.done >= self.quota and self.id not in self.token["done"]:
            self.token["done"].append(self.id)
        self.pass_token()

    def on_message(self, msg):
        t, d = msg.type, msg.data
        if t == "TOKEN":
            if d["gen"] < self.gen:
                self.log("STALE_TOKEN", f"generation {d['gen']} dropped")
                return
            self.gen = d["gen"]
            self.token = {"gen": d["gen"], "seq": d["seq"], "done": list(d["done"])}
            self.last_seq = d["seq"]
            if self.state == WANTED:
                self.enter()
            else:
                self.pass_token()
        elif t == "TOKEN_QUERY":
            self.gen = max(self.gen, d["gen"])
            if self.token:
                self.token["gen"] = self.gen
            self.send(msg.src, "TOKEN_STATE", counted=False, has=self.token is not None,
                      seq=self.last_seq, finished=self.done >= self.quota)
        elif t == "TOKEN_STATE" and self.regen:
            self.regen["replies"][msg.src] = d
            if set(self.regen["replies"]) >= self.live:
                self._finish_regen()

    def on_crash(self, node):
        if not self.cfg["recover"] or self.id != min(self.live):
            return
        self.regen = {"gen": self.gen + 1, "replies": {}}
        self.log("TOKEN_CHECK", f"asking all nodes about the token after node {node} crashed")
        for n in sorted(self.live):
            self.send(n, "TOKEN_QUERY", counted=False, gen=self.regen["gen"])

    def _finish_regen(self):
        replies, gen = self.regen["replies"], self.regen["gen"]
        self.regen = None
        if any(r["has"] for r in replies.values()):
            self.log("TOKEN_OK", "a live node still holds the token")
            return
        self.gen = gen
        self.token = {"gen": gen, "seq": max(r["seq"] for r in replies.values()) + 1,
                      "done": [n for n, r in replies.items() if r["finished"]]}
        self.log("TOKEN_REGENERATED", f"new token, generation {gen}")
        if self.state == WANTED:
            self.enter()
        else:
            self.pass_token()


NODE_TYPES = {"central": CentralNode, "ricart": RicartNode,
              "token": TokenNode, "none": UnsafeNode}


def node_main(algo, cfg, node_id, inboxes, shared):
    """Entry point of a node process."""
    NODE_TYPES[algo](cfg, node_id, inboxes, shared).run()


def coordinator_main(cfg, inboxes, shared):
    Coordinator(cfg, inboxes, shared).run()
