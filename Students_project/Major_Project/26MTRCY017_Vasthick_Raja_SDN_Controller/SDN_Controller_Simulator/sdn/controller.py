"""Central controller: policy checks and flow rule installation."""


class Controller:
    def __init__(self, network, log=print):
        self.net, self.log = network, log
        self.flows = {s: {} for s in network.switches}  # switch -> {match: action}
        self.packet_ins = 0

    def check_policy(self, src, dst, protocol, port):
        """Return the reason for blocking, or None if the traffic is allowed."""
        a, b = self.net.hosts[src]["tenant"], self.net.hosts[dst]["tenant"]
        if a and b and a != b:
            return f"tenant isolation ({a} -> {b})"
        for rule in self.net.firewall:
            if rule["action"] == "deny" and (rule["protocol"], rule["port"]) == (protocol, port):
                return f"firewall ({protocol}/{port})"
        return None

    def packet_in(self, switch, match):
        """Called on a flow table miss. Installs rules and returns the action."""
        self.packet_ins += 1
        src, dst, protocol, port = match
        self.log(f"  packet-in from {switch}: {src} -> {dst} {protocol}/{port}")
        reason = self.check_policy(src, dst, protocol, port)
        if reason:
            self.flows[switch][match] = ("drop", reason)
            return self.flows[switch][match]
        path = self.net.shortest_path(switch, self.net.hosts[dst]["switch"])
        if path is None:
            return ("drop", "destination unreachable")  # not cached: links may return
        for i, hop in enumerate(path):
            nxt = path[i + 1] if i + 1 < len(path) else dst
            self.flows[hop][match] = ("forward", nxt)
        self.log(f"  controller installed path {' -> '.join(path)}")
        return self.flows[switch][match]

    def link_down(self, a, b):
        self.net.set_link(a, b, up=False)
        removed = self._clear(lambda s, act: {s, act[1]} == {a, b})
        self.log(f"  link {a}-{b} DOWN, {removed} flow rules removed")

    def link_up(self, a, b):
        self.net.set_link(a, b, up=True)
        self._clear(lambda s, act: act[0] == "forward")  # shorter paths may exist again
        self.log(f"  link {a}-{b} UP, forwarding rules refreshed")

    def _clear(self, affected):
        """Remove every rule of any flow that has at least one affected rule."""
        stale = {m for s, table in self.flows.items()
                 for m, act in table.items() if affected(s, act)}
        removed = 0
        for table in self.flows.values():
            for match in stale & table.keys():
                del table[match]
                removed += 1
        return removed
