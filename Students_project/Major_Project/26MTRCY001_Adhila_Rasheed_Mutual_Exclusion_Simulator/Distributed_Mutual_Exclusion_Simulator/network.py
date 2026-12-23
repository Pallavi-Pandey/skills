"""Message layer shared by every process.

Each process has one inbox (a multiprocessing.Queue). send() puts a message in
another process's inbox with a delivery time in the future, chosen from a
random network delay. receive() holds early messages back until their delivery
time, so the program behaves as if messages travel over a slow network.

Messages between the same pair of processes are delivered in the order they
were sent (FIFO channels), like a TCP connection.
"""
import heapq
import itertools
import queue
import random
import time
from collections import namedtuple

Message = namedtuple("Message", "src type data")


class Endpoint:
    def __init__(self, node_id, inboxes, cfg, shared):
        self.id = node_id
        self.inboxes = inboxes
        self.inbox = inboxes[node_id]
        self.delay_min = cfg["delay_min"]
        self.delay_max = cfg["delay_max"]
        # A fixed seed per process makes the chosen delays reproducible.
        self.rng = random.Random(cfg["seed"] * 1_000_003 + node_id)
        self.pending = []                    # heap of (deliver_at, order, message)
        self.order = itertools.count()
        self.last_delivery = {}              # per destination, keeps channels FIFO
        self.algo_msgs = shared["algo_msgs"]  # counted per sender, survives crashes
        self.ctrl_msgs = shared["ctrl_msgs"]

    def send(self, dst, mtype, counted=True, **data):
        """Send a message. counted=False is for control traffic (start, stop,
        crash notices, recovery) that is not part of the algorithm itself."""
        deliver_at = time.time() + self.rng.uniform(self.delay_min, self.delay_max)
        deliver_at = max(deliver_at, self.last_delivery.get(dst, 0.0) + 1e-6)
        self.last_delivery[dst] = deliver_at
        self.inboxes[dst].put((deliver_at, self.id, mtype, data))
        counter = self.algo_msgs if counted else self.ctrl_msgs
        with counter.get_lock():
            counter[self.id] += 1

    def _store(self, item):
        heapq.heappush(self.pending, (item[0], next(self.order), item))

    def receive(self, timeout):
        """Return the next delivered Message, or None after `timeout` seconds."""
        end = time.time() + timeout
        while True:
            while True:                      # move everything that has arrived
                try:
                    self._store(self.inbox.get_nowait())
                except queue.Empty:
                    break
            now = time.time()
            if self.pending and self.pending[0][0] <= now:
                _, _, (_, src, mtype, data) = heapq.heappop(self.pending)
                return Message(src, mtype, data)
            if now >= end:
                return None
            wait = end - now
            if self.pending:
                wait = min(wait, self.pending[0][0] - now)
            try:
                self._store(self.inbox.get(timeout=max(wait, 0.0005)))
            except queue.Empty:
                pass
