from pathlib import Path
from network.packet import Packet
from security.firewall import VirtualFirewall
from security.nat import VirtualNAT
from services.overlay import OverlayNetworkManager
from services.vpn_tunnel import VPNTunnelSimulator
from simulation.failure_recovery import FailureRecoveryManager

def run_all(app):
    scenario1(app)
    scenario2(app)
    scenario3(app)
    scenario4(app)
    scenario5(app)

def scenario1(app):
    print("\n" + "="*18 + " SCENARIO 1: SAME-TENANT COMMUNICATION " + "="*18)
    packet = app.forwarder.make_packet("H1", "H2")
    print("Result:", "ALLOWED" if app.forwarder.send(packet) else "BLOCKED")

def scenario2(app):
    print("\n" + "="*18 + " SCENARIO 2: TENANT ISOLATION " + "="*18)
    packet = app.forwarder.make_packet("H1", "H3")
    print("Expected result: BLOCKED")
    print("Result:", "ALLOWED" if app.forwarder.send(packet) else "BLOCKED")

def scenario3(app):
    print("\n" + "="*18 + " SCENARIO 3: FIREWALL AND NAT " + "="*18)
    h = app.topology.host("H1")
    packet = Packet(h.ip, "198.51.100.25", h.mac, "02:ff:ff:ff:ff:ff",
                    h.vlan, 10010, "TCP", 51000, 443, h.tenant, payload="HTTPS request")
    if app.firewall.inspect(packet):
        app.nat.translate(packet)
        print("Service chain: FIREWALL -> NAT -> DESTINATION")
        print("Post-NAT source IP:", packet.source_ip)
    else:
        print("Service chain blocked before NAT")
    app.nat.show_table()

def scenario4(app):
    print("\n" + "="*18 + " SCENARIO 4: VPN / OVERLAY " + "="*18)
    packet = app.forwarder.make_packet("H3", "H4")
    frame = app.overlay.encapsulate(packet, "SiteB")
    tunnel = app.vpn.encapsulate(packet, frame["outer_source"], frame["outer_destination"])
    restored = app.vpn.decapsulate(tunnel)
    inner = app.overlay.decapsulate(frame, expected_vni=packet.vni)
    print("Inner packet preserved:", restored is inner)
    print("Overlay/VPN simulation: SUCCESS (not real encryption)")
    print("Network forwarding across sites:")
    print("Result:", "DELIVERED" if app.forwarder.send(inner) else "BLOCKED")

def scenario5(app):
    print("\n" + "="*18 + " SCENARIO 5: LINK FAILURE AND RECOVERY " + "="*18)
    manager = FailureRecoveryManager(app.topology, app.controller)
    if manager.simulate("H1", "H2", "SW1", "SW2"):
        packet = app.forwarder.make_packet("H1", "H2")
        print("Sending packet after failure using recomputed route:")
        print("Result:", "SUCCESS" if app.forwarder.send(packet) else "FAILED")
        print("Updated flow tables:")
        for sw in app.topology.switches.values():
            sw.show_flows()
