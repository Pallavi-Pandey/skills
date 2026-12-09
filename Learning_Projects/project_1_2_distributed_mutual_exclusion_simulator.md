# Project 1.2: Distributed Mutual Exclusion Simulator

> **Module 1 — Introduction to Distributed Systems**

**Level:** Intermediate | **Time:** 10–12 hours | **Stack:** Python `multiprocessing` or sockets

**Problem Statement**
Several nodes share one resource, a shared log file, that only one node may write at a time. Implement three distributed mutual exclusion algorithms — **Centralized Coordinator**, **Ricart–Agrawala**, and **Token Ring** — and compare them by message count, waiting time, and behaviour when a node fails. Add a deadlock detector that finds cycles in a wait-for graph.

**Features**
- N nodes (default 5) run as separate processes that communicate only through messages.
- The algorithm is chosen at start-up: `--algo central|ricart|token`.
- Each node repeatedly asks to enter the critical section (CS), writes to the shared file, and exits.
- A monitor checks safety: never two nodes in the CS at once.
- Metrics: messages per CS entry and average waiting time.
- A wait-for-graph deadlock detector (DFS cycle detection) for a scenario with several resources.

**Requirements**
- **Safety:** no CS overlap, proven from the timestamps in the shared log.
- **Liveness:** every node that requests the CS eventually enters it.
- Ricart–Agrawala uses Lamport timestamps to break ties.
- A configurable network delay, with a fixed random seed so runs are reproducible.
- Demonstrate what happens when the coordinator, or the token holder, crashes.

**Steps**
1. Build a message layer: `send(node_id, msg)` and `receive()` for each node.
2. Implement the centralized algorithm (REQUEST, GRANT, RELEASE).
3. Implement Ricart–Agrawala (timestamped REQUEST, REPLY, and deferred replies).
4. Implement the token ring.
5. Write the safety checker that reads the shared log.
6. Run 100 CS entries with each algorithm, then tabulate messages per entry (3 vs. 2(N−1) vs. 1 to ∞).
7. Add the wait-for-graph detector and show one deadlock being detected and resolved by choosing a victim.

**Deliverables:** Source code, the metrics comparison table, failure-scenario logs, and a short discussion of which algorithm suits 5 nodes and which suits 500 nodes.

**Concepts:** Mutual exclusion, deadlocks, processes — [Lab 07](../module_1/labs/lab_07_mutual_exclusion/README.md), [Lab 08](../module_1/labs/lab_08_deadlocks/README.md)
