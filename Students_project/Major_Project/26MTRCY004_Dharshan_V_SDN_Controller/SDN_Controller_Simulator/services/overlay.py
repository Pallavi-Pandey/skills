class OverlayNetworkManager:
    def __init__(self, topology):
        self.topology = topology

    def encapsulate(self, packet, destination_site):
        source_site = self.topology.host(packet.source_host).site
        outer_src = self.topology.data["overlay"][source_site]
        outer_dst = self.topology.data["overlay"][destination_site]
        frame = {"outer_source": outer_src, "outer_destination": outer_dst,
                 "vni": packet.vni, "inner_packet": packet}
        print(f"Overlay encapsulation: outer {outer_src} -> {outer_dst}, VNI={packet.vni}")
        return frame

    def decapsulate(self, frame, expected_vni):
        if frame["vni"] != expected_vni:
            raise ValueError("Overlay VNI mismatch; decapsulation rejected")
        print(f"Overlay decapsulation: VNI {frame['vni']} verified; inner packet restored")
        return frame["inner_packet"]
