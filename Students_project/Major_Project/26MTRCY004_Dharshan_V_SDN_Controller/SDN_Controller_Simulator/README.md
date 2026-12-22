# Project 3.2 – Software-Defined Network Controller Simulator

An educational, software-only SDN simulation for Windows 10/11 using Python 3 and NetworkX.

## Features
- JSON-configured two-site network with four virtual switches and six hosts.
- Three tenants using VLAN and VNI identifiers.
- Central controller, packet-in handling, shortest-path routing and priority flow tables.
- Same-tenant forwarding and default cross-tenant isolation.
- Configurable educational firewall and simulated NAT.
- VXLAN-style VNI overlay and VPN-style header encapsulation demonstration.
- Link failure, shortest-path recomputation and flow-table refresh.
- Interactive CLI and five scenarios.

## Requirements
- Python 3.10 or later (Python 3.11 recommended).
- VS Code recommended.
- Internet only for installing Python packages; no cloud service is used.

## Windows PowerShell installation
Open PowerShell in this project directory:

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, run this once in the current terminal:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Run the application:
```powershell
python main.py
```

Choose option `10` to run all five scenarios. Choose `0` to exit.

## Scenario descriptions
1. H1 (Finance) to H2 (Finance): allowed and forwarded through SW1/SW2.
2. H1 (Finance) to H3 (HR): blocked by tenant isolation.
3. HTTPS packet: firewall permits TCP/443, then NAT translates the source address.
4. H3 (HR, Site A) to H4 (HR, Site B): VNI overlay and educational VPN header are demonstrated, then packet forwarding is tested.
5. SW1-SW2 link is removed; controller computes an alternate path and installs flows on the next packet-in.

## Important simulation boundaries
This is not a real OpenFlow controller or hardware switch. Flow tables and packet-in events are modeled in Python. NAT uses a documentation-only public IP address. Overlay/VPN operations demonstrate headers and preservation of an inner packet; they do not encrypt traffic. The recovery manager recomputes the route and clears stale flow entries; the next packet triggers controller installation of new rules.

## Project report notes
Use the terminal output generated on your own machine as actual execution evidence. Do not label expected output as actual output. The simulator is intended for academic demonstration, not production networking.
