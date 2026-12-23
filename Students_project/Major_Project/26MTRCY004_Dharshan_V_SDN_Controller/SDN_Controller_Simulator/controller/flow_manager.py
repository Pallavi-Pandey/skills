class FlowTableManager:
    def __init__(self, topology):
        self.topology = topology
        self.counter = 0

    def install(self, switch_id, match, action, priority=100, rule_id=None):
        self.counter += 1
        rule = {"rule_id": rule_id or f"F{self.counter:04d}",
                "priority": priority, "match": match, "action": action}
        self.topology.switches[switch_id].add_rule(rule)
        return rule
