from pathlib import Path
from controller.sdn_controller import SDNController
from network.topology import TopologyManager
from security.firewall import VirtualFirewall
from security.nat import VirtualNAT
from services.overlay import OverlayNetworkManager
from services.vpn_tunnel import VPNTunnelSimulator
from simulation.packet_logger import PacketTraceLogger
from simulation.packet_forwarding import PacketForwarder
from simulation.failure_recovery import FailureRecoveryManager
from tests import test_scenarios

ROOT = Path(__file__).resolve().parent

class SDNSimulator:
    def __init__(self):
        self.topology = TopologyManager(ROOT / "config" / "topology.json")
        self.controller = SDNController(self.topology)
        self.logger = PacketTraceLogger()
        self.forwarder = PacketForwarder(self.topology, self.controller, self.logger)
        self.firewall = VirtualFirewall()
        self.nat = VirtualNAT()
        self.overlay = OverlayNetworkManager(self.topology)
        self.vpn = VPNTunnelSimulator()

    def show_switches(self):
        print("\n===== VIRTUAL SWITCHES =====")
        for sid, sw in self.topology.switches.items():
            print(f"{sid} | site={sw.site} | neighbours={list(self.topology.graph.neighbors(sid))}")

    def show_flows(self):
        for sw in self.topology.switches.values():
            sw.show_flows()

    def send_interactive(self):
        source = input("Source host (H1-H6): ").strip().upper()
        destination = input("Destination host (H1-H6): ").strip().upper()
        try:
            packet = self.forwarder.make_packet(source, destination)
            self.forwarder.send(packet)
        except (ValueError, KeyError) as exc:
            print("Input error:", exc)

    def menu(self):
        while True:
            print("""
========== SDN CONTROLLER SIMULATOR ==========
1. Display network topology
2. Display all switches
3. Display flow tables
4. Send packet
5. Test tenant isolation
6. Test firewall and NAT
7. Test VPN / overlay
8. Simulate link failure
9. Display network status
10. Run all five scenarios
0. Exit
""")
            choice = input("Select an option: ").strip()
            if choice == "1":
                self.topology.display()
            elif choice == "2":
                self.show_switches()
            elif choice == "3":
                self.show_flows()
            elif choice == "4":
                self.send_interactive()
            elif choice == "5":
                test_scenarios.scenario2(self)
            elif choice == "6":
                test_scenarios.scenario3(self)
            elif choice == "7":
                test_scenarios.scenario4(self)
            elif choice == "8":
                a = input("First switch of failed link (e.g. SW1): ").strip().upper()
                b = input("Second switch of failed link (e.g. SW2): ").strip().upper()
                manager = FailureRecoveryManager(self.topology, self.controller)
                if manager.simulate("H1", "H2", a, b):
                    print("Send H1 to H2 to verify forwarding over the new route.")
            elif choice == "9":
                self.topology.display()
                print("Active links:", list(self.topology.graph.edges()))
            elif choice == "10":
                test_scenarios.run_all(self)
            elif choice == "0":
                print("Exiting SDN Controller Simulator.")
                break
            else:
                print("Invalid option. Enter a number from 0 to 10.")

if __name__ == "__main__":
    SDNSimulator().menu()
