class VPNTunnelSimulator:
    """Header-only tunnel demonstration; this does NOT provide encryption."""
    def encapsulate(self, packet, outer_source, outer_destination):
        print("VPN tunnel: educational encapsulation (NOT encrypted)")
        return {"outer_source": outer_source, "outer_destination": outer_destination,
                "inner_packet": packet, "security_note": "No cryptographic encryption"}
    def decapsulate(self, tunnel_packet):
        print("VPN tunnel: outer header removed; original packet restored")
        return tunnel_packet["inner_packet"]
