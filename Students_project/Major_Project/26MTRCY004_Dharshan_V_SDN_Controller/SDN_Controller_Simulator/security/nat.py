class VirtualNAT:
    def __init__(self, public_ip="203.0.113.10"):
        self.public_ip = public_ip
        self.table = {}

    def translate(self, packet):
        original = packet.source_ip
        self.table[(original, packet.source_port)] = (self.public_ip, packet.source_port)
        packet.metadata["pre_nat_source_ip"] = original
        packet.source_ip = self.public_ip
        print(f"NAT: {original} -> {self.public_ip}")
        return packet

    def reverse_translate(self, public_ip, source_port):
        return self.table.get((next((k[0] for k,v in self.table.items()
                                     if v == (public_ip, source_port)), ""), source_port), None)

    def show_table(self):
        print("\n===== NAT TRANSLATION TABLE =====")
        if not self.table:
            print("  (empty)")
        for (private, port), (public, public_port) in self.table.items():
            print(f"  {public}:{public_port} <-> {private}:{port}")
