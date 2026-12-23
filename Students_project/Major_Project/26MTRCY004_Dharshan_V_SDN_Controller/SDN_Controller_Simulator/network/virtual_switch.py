class VirtualSwitch:
    """A software-only switch with a priority-ordered match/action table."""
    def __init__(self, switch_id, site):
        self.switch_id = switch_id
        self.site = site
        self.flow_table = []

    def add_rule(self, rule):
        # Higher priority rules are checked first.
        self.flow_table = [r for r in self.flow_table if r["rule_id"] != rule["rule_id"]]
        self.flow_table.append(rule)
        self.flow_table.sort(key=lambda r: r["priority"], reverse=True)

    def match(self, packet, input_port=None):
        for rule in self.flow_table:
            m = rule["match"]
            checks = [
                m.get("vlan") is None or m["vlan"] == packet.vlan,
                m.get("src_ip") is None or m["src_ip"] == packet.source_ip,
                m.get("dst_ip") is None or m["dst_ip"] == packet.destination_ip,
                m.get("tenant_id") is None or m["tenant_id"] == packet.tenant_id,
                m.get("input_port") is None or m["input_port"] == input_port,
            ]
            if all(checks):
                return rule
        return None

    def show_flows(self):
        print(f"\n{self.switch_id} FLOW TABLE")
        if not self.flow_table:
            print("  (empty)")
        for r in self.flow_table:
            print(f"  priority={r['priority']} | {r['match']} -> {r['action']} | {r['rule_id']}")
