from network.packet import Packet
from security.tenant_isolation import TenantIsolationManager

class PacketForwarder:
    def __init__(self, topology, controller, logger):
        self.topology, self.controller, self.logger = topology, controller, logger
        self.isolation = TenantIsolationManager()

    def make_packet(self, source_id, destination_id, protocol="TCP", destination_port=443):
        src, dst = self.topology.host(source_id), self.topology.host(destination_id)
        return Packet(src.ip, dst.ip, src.mac, dst.mac, src.vlan,
                      self.topology.data["tenants"][src.tenant]["vni"], protocol,
                      50000, destination_port, src.tenant, source_host=source_id,
                      destination_host=destination_id)

    def send(self, packet):
        src = self.topology.host(packet.source_host)
        dst = self.topology.host(packet.destination_host)
        self.logger.log(f"Packet created: {packet.summary()}")
        allowed, reason = self.isolation.check(src, dst, packet)
        if not allowed:
            self.logger.log(f"DROP: {reason}")
            return False
        try:
            path = self.topology.path(src.switch, dst.switch)
        except Exception as exc:
            self.logger.log(f"DROP: no route available ({exc})")
            return False
        current = path[0]
        for index, sid in enumerate(path):
            current = sid
            rule = self.topology.switches[sid].match(packet)
            if rule is None:
                self.controller.packet_in(sid, packet)
                rule = self.topology.switches[sid].match(packet)
            if rule is None:
                self.logger.log(f"DROP at {sid}: no rule after packet-in")
                return False
            action = rule["action"]
            self.logger.log(f"{sid}: matched {rule['rule_id']} (priority {rule['priority']})")
            if action == "DROP":
                self.logger.log(f"DROP at {sid}: explicit flow rule")
                return False
            if action["type"] == "DELIVER":
                self.logger.log(f"{sid}: DELIVER to {dst.host_id} on port {action['output_port']}")
                self.logger.log("DELIVERY SUCCESS")
                return True
            self.logger.log(f"{sid}: FORWARD out port {action['output_port']} to {action['next_switch']}")
        return False
