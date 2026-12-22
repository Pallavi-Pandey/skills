from .flow_manager import FlowTableManager

class SDNController:
    def __init__(self, topology):
        self.topology = topology
        self.flows = FlowTableManager(topology)

    def packet_in(self, switch_id, packet):
        print(f"PACKET-IN: {switch_id} has no matching flow; notifying controller")
        source = self.topology.host(packet.source_host)
        destination = self.topology.host(packet.destination_host)
        if source.tenant != destination.tenant or source.vlan != destination.vlan:
            self.flows.install(switch_id, {"vlan":packet.vlan, "dst_ip":packet.destination_ip},
                               "DROP", priority=1000)
            raise PermissionError("Controller rejected packet: tenant isolation policy")
        path = self.topology.path(source.switch, destination.switch)
        print("Controller calculated path:", " -> ".join(path))
        for index, sid in enumerate(path):
            if index < len(path)-1:
                next_switch = path[index+1]
                output_port = self.topology.port_to(sid, next_switch)
                action = {"type":"FORWARD", "output_port":output_port, "next_switch":next_switch}
            else:
                action = {"type":"DELIVER", "output_port":self.topology.host_port(destination.host_id),
                          "destination_host":destination.host_id}
            self.flows.install(sid, {"vlan":packet.vlan, "dst_ip":packet.destination_ip},
                               action, priority=100)
        return path
