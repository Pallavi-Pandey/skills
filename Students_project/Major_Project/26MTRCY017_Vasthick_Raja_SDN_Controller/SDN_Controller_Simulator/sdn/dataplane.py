"""Packet forwarding, NAT, VXLAN style overlay and VPN style tunnel headers."""


class DataPlane:
    def __init__(self, network, controller, log=print):
        self.net, self.ctrl, self.log = network, controller, log
        self.nat_table = {}  # (private ip, source port) -> public port

    def nat(self, ip, sport):
        public = self.nat_table.setdefault((ip, sport), 40000 + len(self.nat_table))
        return self.net.nat_ip, public

    def send(self, src, dst, protocol="tcp", port=80, sport=5000):
        """Send one packet. Returns (delivered, path or drop reason, packet)."""
        hosts = self.net.hosts
        if src not in hosts or dst not in hosts:
            raise ValueError("unknown host")
        packet = {"src_ip": hosts[src]["ip"], "dst_ip": hosts[dst]["ip"],
                  "protocol": protocol, "port": port}
        match = (src, dst, protocol, port)
        switch, path = hosts[src]["switch"], []
        self.log(f"{src} -> {dst} {protocol}/{port}")
        while switch != dst:
            path.append(switch)
            action, value = self.ctrl.flows[switch].get(match) or self.ctrl.packet_in(switch, match)
            if action == "drop":
                self.log(f"  DROPPED at {switch}: {value}")
                return False, value, packet
            switch = value

        tenant = hosts[src]["tenant"]
        if hosts[dst]["tenant"] is None:  # external destination
            packet["src_ip"], packet["src_port"] = self.nat(packet["src_ip"], sport)
            self.log(f"  NAT: source is now {packet['src_ip']}:{packet['src_port']}")
        elif self.net.switches[path[0]] != self.net.switches[path[-1]]:  # across sites
            vni = self.net.tenants[tenant]["vni"]
            outer = {"tunnel": f"{self.net.switches[path[0]]} => {self.net.switches[path[-1]]}",
                     "vni": vni, "inner": dict(packet)}
            self.log(f"  VXLAN overlay: VNI {vni}, tunnel {outer['tunnel']} (not encrypted)")
            packet = outer["inner"]  # far end removes the outer header
        self.log(f"  DELIVERED via {' -> '.join(path)}")
        return True, path, packet
