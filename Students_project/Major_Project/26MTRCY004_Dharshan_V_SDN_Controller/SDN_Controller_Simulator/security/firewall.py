class VirtualFirewall:
    """Configurable educational firewall. First matching rule wins."""
    def __init__(self, rules=None):
        self.rules = rules or [
            {"name":"Allow HTTPS", "action":"ALLOW", "protocol":"TCP", "dst_port":443, "tenant":None},
            {"name":"Block Telnet", "action":"BLOCK", "protocol":"TCP", "dst_port":23, "tenant":None},
            {"name":"Default deny", "action":"BLOCK", "protocol":None, "dst_port":None, "tenant":None}
        ]

    def inspect(self, packet):
        for rule in self.rules:
            if ((rule["protocol"] is None or rule["protocol"] == packet.protocol) and
                (rule["dst_port"] is None or rule["dst_port"] == packet.destination_port) and
                (rule["tenant"] is None or rule["tenant"] == packet.tenant_id)):
                print(f"Firewall: {rule['action']} ({rule['name']})")
                return rule["action"] == "ALLOW"
        print("Firewall: BLOCK (implicit default deny)")
        return False
