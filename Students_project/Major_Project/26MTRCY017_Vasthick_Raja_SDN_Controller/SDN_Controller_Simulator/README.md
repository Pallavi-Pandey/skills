# SDN Controller Simulator

A software simulation of a central SDN controller managing four switches across two sites.

## Features
- Topology, tenants and firewall rules loaded from `topology.json`
- Packet-in handling, shortest path routing and per-switch flow tables
- Tenant isolation, firewall and source NAT
- VXLAN style overlay between sites
- Rerouting after a link failure

## Run
    python main.py          # interactive menu
    python main.py --demo   # all scenarios
    python -m unittest discover tests

## Limits
This is a model, not a real OpenFlow controller. NAT and the overlay only change headers,
and nothing is encrypted.
