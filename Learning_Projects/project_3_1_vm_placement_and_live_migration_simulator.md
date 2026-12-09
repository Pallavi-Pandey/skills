# Project 3.1: VM Placement and Live Migration Simulator

> **Module 3 — Virtualization and Cloud Computing**

**Level:** Intermediate | **Time:** 10–12 hours | **Stack:** Python, `matplotlib`

**Problem Statement**
A small data centre has several physical hosts with different CPU, memory and storage capacity. Build a simulator that places incoming VM requests onto hosts using different allocation policies, tracks each VM through its lifecycle, and **live-migrates** VMs to relieve overloaded hosts or empty a host for maintenance. Extend the single-host idea of the [Mini Hypervisor Simulator](../Hands_on_Projects/project_mini_hypervisor/README.md) to a cluster.

**Features**
- A cluster of 4–8 hosts, each with vCPU (with an overcommit ratio), memory and disk capacity.
- VM templates (`small`, `medium`, `large`) and the lifecycle: `created → running → paused → stopped → deleted`.
- Placement policies: First-Fit, Best-Fit, and Worst-Fit (load spreading).
- Live migration with a pre-copy model: estimate downtime and total migration time from memory size, dirty-page rate, and bandwidth.
- Triggers: a host above 80% CPU utilisation (hotspot), or host evacuation for maintenance.
- Reports for each host showing utilisation, the number of VMs, and fragmentation.

**Requirements**
- Read a workload trace (CSV of arrivals and departures), or generate one randomly with a seed.
- Reject a VM that cannot be placed, and count the rejection rate for each policy.
- Migration never violates the destination host's capacity.
- Plot cluster utilisation over time for each policy.
- Compute active hosts and estimated energy, to show the effect of consolidation.

**Steps**
1. Model the `Host`, `VM` and `Template` classes with resource and state fields.
2. Implement the lifecycle transitions and the rules for releasing resources.
3. Implement the three placement policies.
4. Build the event-driven simulation loop over the workload trace.
5. Add hotspot detection and live migration with the pre-copy time model.
6. Add maintenance evacuation.
7. Run all the policies on the same trace and compare rejection rate, active hosts, and migrations.

**Deliverables:** Simulator source, the trace file, comparison graphs, and a write-up of how dirty-page rate affects migration time.

**Concepts:** [03 CPU](../module_3/theory/03_cpu_management.md), [04 Memory](../module_3/theory/04_memory_management.md), [09–12 VM Information Models](../module_3/theory/09_vm_resource_and_state_models.md), [14 Cloud Mathematical Models](../module_3/theory/14_cloud_mathematical_models.md)
