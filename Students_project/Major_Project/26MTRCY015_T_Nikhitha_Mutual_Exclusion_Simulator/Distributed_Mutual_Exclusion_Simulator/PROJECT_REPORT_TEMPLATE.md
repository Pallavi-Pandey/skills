# Project Report: Distributed Mutual Exclusion Simulator

## 1. Aim
To simulate and compare Centralized Coordinator, Ricart–Agrawala, and Token
Ring algorithms for controlling access to a shared critical section.

## 2. Problem statement
Multiple nodes request access to one shared resource. Only one node must be
allowed to enter the critical section at a time. The project records requests,
message counts, waiting time, and failure behaviour.

## 3. Tools and technologies
- Python 3
- CSV and JSON for logs and metrics
- Message-driven simulation with a reproducible random seed
- Depth-first search (DFS) for deadlock detection

## 4. System design
Each logical node requests access to a shared critical section. The selected
algorithm determines the messages exchanged. The simulator records entry and
exit timestamps in `output/shared_log.csv`. A safety checker verifies that
completed critical-section intervals do not overlap.

## 5. Algorithms
### 5.1 Centralized Coordinator
A node sends REQUEST to the coordinator. The coordinator sends GRANT. After
leaving the critical section, the node sends RELEASE. The basic message cost
is 3 messages per entry.

### 5.2 Ricart–Agrawala
A requesting node sends a timestamped REQUEST to every other node and waits
for REPLY messages. Lamport timestamps establish request ordering. The basic
message cost is `2(N − 1)` messages per entry.

### 5.3 Token Ring
Nodes are arranged in a logical ring. A node enters the critical section only
when it holds the unique token. Token-message cost depends on the number of
hops required to reach the requester.

## 6. Metrics
The program calculates:
- Total completed critical-section entries
- Total messages and messages per completed entry
- Average waiting time
- Safety-check result

Run `python main.py --compare --nodes 5 --entries 100` and insert the generated
`output/comparison.csv` table or a screenshot here.

## 7. Failure scenarios
### Coordinator failure
Run `python main.py --algo central --nodes 5 --entries 20 --fail coordinator`.
After the coordinator fails, later requests are marked blocked. This demonstrates
the coordinator as a single point of failure.

### Token loss
Run `python main.py --algo token --nodes 5 --entries 20 --fail token`.
After token loss, later requests are blocked because no node can enter without
the token.

## 8. Deadlock detection
A wait-for graph contains an edge A -> B when A waits for a resource held by B.
DFS detects a cycle. The demonstration selects a victim node and prints a
resolution action that releases its resource.

## 9. Results and discussion
For a small group such as 5 nodes, the centralized approach is simple and has
a fixed three-message exchange, but it depends on the coordinator. Ricart–
Agrawala is decentralized but requires `2(N − 1)` messages per entry. Token
Ring can reduce repeated request/reply traffic, but token loss must be handled.
For 500 nodes, token-based coordination may be attractive when token recovery
is designed properly.

## 10. Limitations
This project is a deterministic educational simulator. Nodes are logical
participants communicating through an internal message bus; they are not
separate operating-system processes or real network hosts. Failure scenarios
model blocked progress and do not implement coordinator election or token
regeneration. These limitations should be considered when interpreting results.

## 11. Conclusion
The project demonstrates the main message flows, compares communication cost,
checks critical-section safety from timestamps, illustrates coordinator/token
failure, and detects a deadlock cycle using DFS.
