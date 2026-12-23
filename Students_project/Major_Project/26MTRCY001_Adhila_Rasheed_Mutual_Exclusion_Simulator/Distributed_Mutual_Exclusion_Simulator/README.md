# Distributed Mutual Exclusion Simulator

Distributed Computing (25MTCSEDE52) project 1.2, M.Tech Cybersecurity, JAIN (Deemed-to-be University).
**Student:** Adhila Rasheed (26MTRCY001)

Several nodes share one resource, which only one node may use at a time. The simulator implements three distributed mutual exclusion algorithms and compares them:

- **Centralized coordinator:** REQUEST, GRANT, RELEASE
- **Ricart–Agrawala:** timestamped REQUEST and REPLY with deferred replies, using Lamport clocks
- **Token ring:** a single token travels around the ring

It also includes a wait-for-graph deadlock detector.

Each node is a separate process (`multiprocessing`), and nodes communicate only through messages. The network has a configurable random delay with a fixed seed.

## Requirements

Python 3.8 or newer. There are no extra packages. It runs on Linux, macOS and Windows.

## Quick start

```bash
python3 mutex_sim.py --algo all          # run every algorithm and print the comparison table
python3 deadlock.py                      # deadlock detection demo
```

## Running one algorithm

```bash
python3 mutex_sim.py --algo central
python3 mutex_sim.py --algo ricart
python3 mutex_sim.py --algo token
python3 mutex_sim.py --algo none         # no mutual exclusion: the checker reports the violations
```

| Option | Default | Meaning |
|---|---|---|
| `--nodes` | 5 | Number of nodes |
| `--entries` | 100 | Total CS entries, split evenly across the nodes |
| `--delay-min`, `--delay-max` | 1, 10 | Network delay range, in ms |
| `--cs-time` | 5 | Time spent inside the CS, in ms |
| `--think` | 20 | Maximum pause between a node's requests, in ms |
| `--seed` | 42 | Random seed, so runs are reproducible |
| `--timeout` | 60 | Seconds before a run is declared stuck |
| `--out` | `results` | Folder for the logs |

## Failure scenarios

```bash
python3 mutex_sim.py --algo central --crash coordinator                  # coordinator crashes, node 1 takes over
python3 mutex_sim.py --algo central --crash coordinator --no-recovery    # without recovery: every node waits forever
python3 mutex_sim.py --algo token --crash token-holder                   # node 3 crashes in the CS with the token
python3 mutex_sim.py --algo token --crash token-holder --no-recovery
```

Use `--crash-after` to choose when the crash happens: after that many GRANTs for the coordinator, or on that CS entry for the token holder. Use `--crash-node` to choose which node crashes with the token.

**Recovery.** The supervisor acts as a failure detector and tells every node which process crashed.

- **Coordinator crash:** the live node with the lowest id becomes the new coordinator. It asks every node for its state (in the CS, waiting or idle) and rebuilds the queue from the answers. Messages carry an epoch number, so a late GRANT from the dead coordinator is ignored.
- **Token holder crash:** the lowest live node asks everyone whether they hold the token. If nobody does, it creates a new token with a higher generation number, so an old token can never come back.

## Safety and liveness check

```bash
python3 safety_check.py results/central_log.csv results/central_counter.txt
```

Every node writes REQUEST, ENTER, EXIT and CRASH lines to one shared log (`time,node,event,lamport,detail`). The checker proves safety in three ways:

1. **Timestamps:** the ENTER–EXIT intervals of different nodes never overlap.
2. **File order:** reading the log from top to bottom, there is never more than one node between ENTER and EXIT.
3. **Lamport timestamps:** every ENTER has a higher Lamport timestamp than the EXIT before it.

It also checks two more things:

- **The shared counter:** inside the CS, each node increments a counter file with a slow, unprotected read-and-write. If two nodes ever overlapped, an update would be lost.
- **Liveness:** every request was eventually granted.

While the program runs, a live monitor also counts how many nodes are inside the CS at once.

## Deadlock detection

```bash
python3 deadlock.py                          # classic 4-process cycle
python3 deadlock.py --victim fewest          # victim = process holding the fewest resources
python3 deadlock.py --random --procs 6 --resources 4 --seed 7
python3 deadlock.py --dot results/wfg.dot    # write the wait-for graph for Graphviz
```

The detector builds the wait-for graph, where an edge P → Q means P waits for a resource that Q holds. It finds cycles with a depth-first search, then aborts a victim to break the deadlock. By default the victim is the youngest process in the cycle.

## Files

| File | Purpose |
|---|---|
| `mutex_sim.py` | Starts the processes, acts as the failure detector and prints the metrics |
| `nodes.py` | The three algorithms, the coordinator and the recovery logic |
| `network.py` | Message layer: `send()` and `receive()` with random delay and FIFO channels |
| `safety_check.py` | Checks safety and liveness from the shared log |
| `deadlock.py` | Wait-for-graph deadlock detector |

The project report (`../Project_Report.pdf`) and the demo video (`../Demo_Video.mp4`) are in the folder above this one.
