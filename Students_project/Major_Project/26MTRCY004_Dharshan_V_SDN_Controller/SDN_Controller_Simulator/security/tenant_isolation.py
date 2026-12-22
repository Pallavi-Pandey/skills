class TenantIsolationManager:
    def check(self, source_host, destination_host, packet):
        if source_host.tenant != destination_host.tenant:
            return False, (f"Tenant mismatch: {source_host.tenant} cannot communicate "
                           f"with {destination_host.tenant}")
        if source_host.vlan != destination_host.vlan or packet.vlan != source_host.vlan:
            return False, "VLAN mismatch; packet rejected"
        if packet.tenant_id != source_host.tenant:
            return False, "Packet tenant identity does not match source host"
        return True, "Same tenant and VLAN"
