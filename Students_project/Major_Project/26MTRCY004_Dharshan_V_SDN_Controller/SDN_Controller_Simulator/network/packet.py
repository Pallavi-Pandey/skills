from dataclasses import dataclass, field
from typing import Any

@dataclass
class Packet:
    source_ip: str
    destination_ip: str
    source_mac: str
    destination_mac: str
    vlan: int
    vni: int
    protocol: str = "TCP"
    source_port: int = 50000
    destination_port: int = 443
    tenant_id: str = ""
    payload: str = "Academic SDN simulation packet"
    source_host: str = ""
    destination_host: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def summary(self):
        return (f"{self.source_ip} -> {self.destination_ip} | VLAN={self.vlan} "
                f"VNI={self.vni} | {self.protocol}/{self.destination_port} | tenant={self.tenant_id}")
