# Project 5.1: Auto-Scaling Load Balancer with Cloud Bursting

> **Module 5 — Cloud Computing Architecture**

**Level:** Advanced | **Time:** 15–20 hours | **Stack:** Python (`asyncio` / `aiohttp`), Docker Compose, `matplotlib` or Grafana

**Problem Statement**
Build a cloud front end that spreads incoming requests over a pool of virtual server instances, adds or removes instances automatically as load changes (**dynamic scalability**), detects and replaces failed instances (**dynamic failure detection and recovery**), and **bursts** overflow traffic to a secondary "public cloud" pool when the private pool is at its maximum size.

**Features**
- A service load balancer with round-robin, least-connections and weighted policies.
- An auto-scaler driven by a metric: scale out when average CPU or latency stays above a threshold for N seconds, and scale in when it stays below; with a cool-down period.
- Health checks: an unhealthy instance is removed and replaced automatically.
- Cloud bursting: once the private pool reaches its maximum, extra instances start in a "public" pool that carries a cost tag.
- Zero-downtime rolling update: replace instances one at a time with a new version.
- A live dashboard of request rate, instance count, latency, and cost.

**Requirements**
- Backends are containers (or processes) started and stopped through the Docker SDK.
- A load generator produces ramp, spike and steady traffic patterns.
- No request fails during a rolling update or a single-instance crash (measure the error rate).
- Configuration file: minimum and maximum instances, thresholds, cool-down, and burst cost.

**Steps**
1. Build a backend service that simulates CPU work for each request.
2. Build the load balancer and implement the three policies.
3. Add health checks and automatic replacement.
4. Add the auto-scaler loop with thresholds and cool-down.
5. Add the burst pool and the cost accounting.
6. Implement the rolling update.
7. Run the traffic patterns, kill instances at random, and plot the results.

**Deliverables:** Source code, the Docker Compose file, graphs (load against instance count, and latency), and a write-up comparing elastic capacity with static provisioning.

**Concepts:** [01 Workload Distribution](../module_5/theory/01_workload_distribution_and_pooling.md), [02 Scalability & Elasticity](../module_5/theory/02_scalability_and_elasticity.md), [03 Load Balancing & Bursting](../module_5/theory/03_load_balancing_and_cloud_bursting.md), [06 Zero Downtime](../module_5/theory/06_relocation_zero_downtime_and_balancing.md), [07 Failure Recovery](../module_5/theory/07_reservation_and_failure_recovery.md)
