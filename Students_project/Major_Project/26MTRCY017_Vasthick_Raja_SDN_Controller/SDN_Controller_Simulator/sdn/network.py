"""Topology: switches, links, hosts and shortest paths."""
import json
from collections import deque


class Network:
    def __init__(self, path):
        with open(path) as f:
            data = json.load(f)
        self.switches = data["switches"]  # name -> site
        self.hosts = data["hosts"]
        self.tenants = data["tenants"]
        self.firewall = data["firewall"]
        self.nat_ip = data["nat_public_ip"]
        self.links = {frozenset(link) for link in data["links"]}
        self.down = set()

    def set_link(self, a, b, up):
        link = frozenset((a, b))
        if link not in self.links:
            raise ValueError(f"no link between {a} and {b}")
        self.down.discard(link) if up else self.down.add(link)

    def neighbours(self, switch):
        for link in self.links - self.down:
            if switch in link:
                yield next(iter(link - {switch}))

    def shortest_path(self, start, end):
        """Breadth first search (fewest hops). Returns None if unreachable."""
        queue, seen = deque([[start]]), {start}
        while queue:
            path = queue.popleft()
            if path[-1] == end:
                return path
            for nxt in sorted(self.neighbours(path[-1])):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(path + [nxt])
        return None
