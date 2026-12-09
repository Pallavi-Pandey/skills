# Project 3.2: Software-Defined Network Controller Simulator

> **Module 3 — Virtualization and Cloud Computing**

**Level:** Intermediate | **Time:** 10–12 hours | **Stack:** Python (`networkx`); optional Mininet + Ryu on Linux

**Problem Statement**
Model a multi-tenant data centre network in which a central **SDN controller** programs simple switches. Tenants are isolated with VLANs (or VXLAN-style overlay IDs). The controller computes paths, installs flow rules, and chains network functions (firewall, NAT) as software — **NFV** — instead of as dedicated hardware boxes.

**Features**
- A topology of switches and hosts loaded from JSON (for example a small leaf-spine design).
- Tenant isolation: every host has a VLAN or VNI, and traffic between tenants is dropped.
- The controller computes shortest paths and installs match→action flow tables on each switch.
- Packets are forwarded hop by hop through the flow tables; on a table miss the switch asks the controller.
- NFV service chain: a tenant's traffic passes through a virtual firewall and then a NAT before leaving.
- Link failure: the controller recomputes routes and reprograms the switches.
- A VPN-style encrypted tunnel between two sites (a simulated encapsulation header).

**Requirements**
- Print each switch's flow table on demand.
- Trace a packet and print the path it takes and the action applied at each hop.
- Prove isolation: a ping from tenant A to tenant B is dropped even on the same physical switch.
- Recovery after a link failure is visible in the next packet trace.

**Steps**
1. Define the topology format and load it into a graph.
2. Implement the switch model with a flow table, and the packet model with VLAN and VNI fields.
3. Implement the controller: path computation and flow installation.
4. Add tenant isolation rules.
5. Implement the firewall and NAT as chainable functions.
6. Add overlay encapsulation and decapsulation for traffic between sites.
7. Inject a link failure and demonstrate rerouting. (Optional: reproduce one scenario in Mininet.)

**Deliverables:** Source code, the topology file, packet-trace outputs for 5 scenarios, and a diagram comparing a traditional network with an SDN control plane.

**Concepts:** [06 VLAN & VPN](../module_3/theory/06_vlan_and_vpn.md), [07 SDN & NFV](../module_3/theory/07_sdn_and_nfv.md), [08 Overlay Networks](../module_3/theory/08_overlay_networks.md)
