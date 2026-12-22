from dataclasses import dataclass

@dataclass
class VirtualHost:
    host_id: str
    ip: str
    mac: str
    tenant: str
    vlan: int
    site: str
    switch: str

    def describe(self):
        return (f"{self.host_id}: IP={self.ip}, MAC={self.mac}, "
                f"tenant={self.tenant}, VLAN={self.vlan}, site={self.site}, switch={self.switch}")
