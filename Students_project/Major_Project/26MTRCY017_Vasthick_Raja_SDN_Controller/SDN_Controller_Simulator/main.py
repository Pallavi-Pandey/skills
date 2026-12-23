"""SDN Controller Simulator: menu and demonstration scenarios."""
import argparse
import os

from sdn.controller import Controller
from sdn.dataplane import DataPlane
from sdn.network import Network

TOPOLOGY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "topology.json")


def build(log=print):
    net = Network(TOPOLOGY)
    ctrl = Controller(net, log)
    return net, ctrl, DataPlane(net, ctrl, log)


def title(text):
    print(f"\n=== {text} ===")


def scenarios():
    net, ctrl, plane = build()
    title("1. Same tenant (first packet goes to the controller)")
    plane.send("H1", "H2")
    print("  second packet uses the installed rules:")
    plane.send("H1", "H2")
    title("2. Tenant isolation")
    plane.send("H1", "H3")
    title("3. Firewall and NAT")
    plane.send("H1", "WEB", "tcp", 23)
    plane.send("H1", "WEB", "tcp", 443)
    title("4. Cross site overlay")
    plane.send("H3", "H4")
    title("5. Link failure and recovery")
    ctrl.link_down("SW1", "SW2")
    plane.send("H1", "H2")
    ctrl.link_up("SW1", "SW2")
    plane.send("H1", "H2")
    print(f"\nController handled {ctrl.packet_ins} packet-in events.")


def menu():
    net, ctrl, plane = build()
    while True:
        print("\n1) Send packet  2) Link down  3) Link up  4) Flow tables  5) Hosts  "
              "6) Run scenarios  0) Exit")
        try:
            choice = input("Choice: ").strip()
            if choice == "0":
                return
            if choice == "1":
                src = input("Source host: ").strip().upper()
                dst = input("Destination host: ").strip().upper()
                protocol = input("Protocol [tcp]: ").strip().lower() or "tcp"
                port = int(input("Port [80]: ").strip() or 80)
                plane.send(src, dst, protocol, port)
            elif choice in ("2", "3"):
                a = input("First switch: ").strip().upper()
                b = input("Second switch: ").strip().upper()
                (ctrl.link_down if choice == "2" else ctrl.link_up)(a, b)
            elif choice == "4":
                for switch, table in ctrl.flows.items():
                    print(switch)
                    for (src, dst, protocol, port), (action, value) in table.items():
                        print(f"  {src}->{dst} {protocol}/{port}: {action} {value}")
            elif choice == "5":
                for name, h in net.hosts.items():
                    print(f"  {name:<4}{h['ip']:<15}{h['switch']}  {h['tenant'] or 'external'}")
            elif choice == "6":
                scenarios()
        except ValueError as error:
            print("Error:", error)
        except (EOFError, KeyboardInterrupt):
            return


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SDN controller simulator")
    parser.add_argument("--demo", action="store_true", help="run all scenarios and exit")
    scenarios() if parser.parse_args().demo else menu()
