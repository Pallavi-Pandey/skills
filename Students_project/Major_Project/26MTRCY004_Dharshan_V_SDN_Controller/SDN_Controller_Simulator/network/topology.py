import json
from pathlib import Path
import networkx as nx
from .virtual_host import VirtualHost
from .virtual_switch import VirtualSwitch

class TopologyManager:
    def __init__(self, config_path):
        self.config_path = Path(config_path)
        with self.config_path.open("r", encoding="utf-8") as f:
            self.data = json.load(f)
        self.graph = nx.Graph()
        self.switches = {}
        self.hosts = {}
        self.host_ports = self.data["host_ports"]
        self._load()

    def _load(self):
        for item in self.data["switches"]:
            self.graph.add_node(item["id"], site=item["site"])
            self.switches[item["id"]] = VirtualSwitch(item["id"], item["site"])
        for link in self.data["links"]:
            self.graph.add_edge(link["a"], link["b"], weight=link.get("cost", 1),
                                ports=link["ports"], enabled=True)
        for h in self.data["hosts"]:
            self.hosts[h["id"]] = VirtualHost(h["id"], h["ip"], h["mac"], h["tenant"],
                                                h["vlan"], h["site"], h["switch"])

    def host(self, host_id):
        if host_id not in self.hosts:
            raise ValueError(f"Unknown host: {host_id}")
        return self.hosts[host_id]

    def path(self, source_switch, destination_switch):
        return nx.shortest_path(self.graph, source_switch, destination_switch, weight="weight")

    def port_to(self, current, next_switch):
        return self.graph[current][next_switch]["ports"][current]

    def host_port(self, host_id):
        return self.host_ports[host_id]["port"]

    def display(self):
        print("\n===== NETWORK TOPOLOGY =====")
        for sid, sw in self.switches.items():
            neighbours = sorted(self.graph.neighbors(sid))
            attached = [h.host_id for h in self.hosts.values() if h.switch == sid]
            print(f"{sid} ({sw.site}) | neighbours={neighbours} | hosts={attached}")
        print("Links:", list(self.graph.edges()))
