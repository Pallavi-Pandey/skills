# Distributed Mutual Exclusion Simulator

A compact Python project demonstrating three mutual-exclusion approaches:
Centralized Coordinator, Ricart–Agrawala, and Token Ring.

## Important implementation note
This is a **deterministic, message-driven educational simulator**. Nodes are
represented as logical participants and communicate through a `MessageBus`.
It is intentionally kept small and dependency-free for a quick classroom demo;
it does not launch separate operating-system processes or provide real network
fault tolerance. Network delay is simulated and reproducible using a fixed seed.

## Requirements
- Python 3.9 or newer
- No third-party packages

## Setup
1. Extract the ZIP.
2. Open a terminal in the extracted `distributed_mutual_exclusion_simulator` folder.
3. Run `python --version` to verify Python.
4. Run the commands below.

Windows may use `py` instead of `python`.

## Run commands

```bash
# Run each algorithm for 100 critical-section requests
python main.py --algo central --nodes 5 --entries 100
python main.py --algo ricart --nodes 5 --entries 100
python main.py --algo token --nodes 5 --entries 100

# Compare all three algorithms and create comparison.csv
python main.py --compare --nodes 5 --entries 100 --delay 0.01 --seed 7

# Demonstrate coordinator failure
python main.py --algo central --nodes 5 --entries 20 --fail coordinator

# Demonstrate token loss
python main.py --algo token --nodes 5 --entries 20 --fail token

# Demonstrate wait-for graph cycle detection
python main.py --deadlock-demo
```

## Output files
The `output` folder contains:
- `shared_log.csv` — CS entry/exit log and status
- `comparison.csv` — comparison of the three algorithms
- `*_metrics.json` — metrics for each algorithm
- `message_trace.json` — message trace for the most recent run

## Algorithms (simple explanation)
- **Centralized:** a node sends REQUEST to the coordinator, receives GRANT,
  enters the critical section, then sends RELEASE. Three messages per entry.
- **Ricart–Agrawala:** a node sends timestamped REQUEST messages to all other
  nodes and waits for their REPLY messages. `2 × (N − 1)` messages per entry.
- **Token Ring:** a unique token circulates around the logical ring. A node
  can enter the critical section when it receives the token. The number of
  token messages depends on the number of hops (and can be zero if already held).

## Safety and liveness
The safety checker reads the shared CSV log and checks that completed critical
section intervals do not overlap. In normal runs, requests are serialized by
the simulator, so the safety check should be `true`. The failure demonstrations
show requests blocked after the coordinator or token is marked unavailable.
This illustrates loss of liveness; no recovery/election protocol is implemented.

## Deadlock detector
The wait-for graph uses directed edges `A -> B` to mean A is waiting for B.
Depth-first search detects a cycle. The demo selects one node in the cycle as
a victim and prints the resolution action.

## Demo recording plan (2–3 minutes)
1. Show the project folder and `main.py`.
2. Run the three individual algorithm commands.
3. Run `python main.py --compare --nodes 5 --entries 100`.
4. Open `output/comparison.csv` and `output/shared_log.csv`.
5. Run the coordinator failure and token failure commands.
6. Run `python main.py --deadlock-demo`.
7. End by showing the safety check and explaining that a cycle indicates deadlock.

## Short discussion for report
For **5 nodes**, the centralized algorithm is easy to implement and has a
small fixed cost of 3 messages per entry, but the coordinator is a single
point of failure. Ricart–Agrawala avoids a central coordinator but needs
`2(N−1)` messages per entry, which becomes expensive as the group grows.
For **500 nodes**, a token-based approach can reduce request traffic, although
token management and token-loss recovery become important. A production system
would need failure detection, recovery, and real network/process concurrency.
