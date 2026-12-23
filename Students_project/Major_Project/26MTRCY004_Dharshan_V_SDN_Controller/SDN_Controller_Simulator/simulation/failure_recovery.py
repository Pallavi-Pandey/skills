import networkx as nx

class FailureRecoveryManager:
    def __init__(self, topology, controller):
        self.topology, self.controller = topology, controller

    def simulate(self, source_host, destination_host, link_a, link_b):
        src, dst = self.topology.host(source_host), self.topology.host(destination_host)
        original = self.topology.path(src.switch, dst.switch)
        print("Original route:", " -> ".join(original))
        if not self.topology.graph.has_edge(link_a, link_b):
            print("ERROR: selected link does not exist")
            return False
        print(f"Link failure: {link_a} <-> {link_b}")
        self.topology.graph.remove_edge(link_a, link_b)
        # Remove stale forwarding rules so the next packet triggers packet-in.
        for sw in self.topology.switches.values():
            sw.flow_table.clear()
        try:
            new_path = self.topology.path(src.switch, dst.switch)
            print("New route:", " -> ".join(new_path))
            print("Controller: recomputing route and reinstalling flow rules on demand")
            return True
        except nx.NetworkXNoPath:
            print("Destination unreachable: no alternate path")
            return False
