
# M.Tech Mini-Project Report
## Distributed Systems Reliability Lab: Interactive Study of Fault Tolerance and Security

**Department of Computer Science and Engineering**  
**Faculty of Engineering and Technology**  
**JAIN (Deemed-to-be University)**

**Subject:** Distributed Computing  
**Subject Code:** 24MTCSE103  
**Module Focus:** Module 2 — Fault Tolerance and Security in Distributed Systems  

**Submitted by:** Anoop S N  
**USN:** 26MTRCY002  

---

## Abstract

Distributed systems operate across multiple processes and machines whose components may fail independently, communicate over unreliable networks, or be exposed to malicious actors. Module 2 of Distributed Computing (24MTCSE103) introduces fault classification, fault-tolerance approaches, consistency and the CAP theorem, and distributed security. This mini-project implements a browser-based interactive workbench to support postgraduate analysis of these topics.

The application contains four simulation laboratories: crash versus Byzantine fault classification; proactive versus reactive fault tolerance; CAP and the consistency spectrum; and the CIA triad with common distributed threats and controls. A scenario-based “Architect the Fix” activity and an end-of-module diagnostic quiz encourage evaluation of design alternatives under explicit constraints. Experience points, milestones and quiz progress are persisted locally in the browser. The implementation uses React, Vite, Tailwind CSS and Lucide icons and requires no backend service.

The simulations are intentionally educational abstractions. They expose important assumptions and trade-offs but do not claim to implement a production consensus algorithm, distributed database, cryptographic protocol or benchmark environment.

## 1. Objectives and CO2 Mapping

### 1.1 Project objectives

1. Demonstrate the distinction between crash and Byzantine faults through controlled replica-failure scenarios.
2. Compare proactive and reactive fault-tolerance strategies using an interactive server-health model.
3. Analyse the availability/consistency trade-off during a network partition and distinguish four consistency models.
4. Evaluate security controls against confidentiality, integrity and availability threats.
5. Develop evidence-based architecture decisions using incident-response scenarios and L4 diagnostic questions.
6. Provide immediate local execution and persistent learner progress without a server or database.

### 1.2 Course outcome alignment

The uploaded course outline identifies **CO2** as: “Examine fault tolerance approaches, consistency models, and security mechanisms to enhance distributed system reliability,” at **Bloom’s Taxonomy Level L4**. Module 2 is allocated nine hours. Its listed scope includes crash and Byzantine faults; proactive self-healing, pre-emptive migration and system rejuvenation; reactive checkpoint-restart, job migration and replication; consistency spectrum, CAP theorem and consistency models in practice; and security topics including CIA, threats, authentication, authorization, encryption, secure communication protocols, access control, trust management, privacy-preserving methods, auditing and monitoring.

| CO2 expectation | Application evidence | L4 activity |
|---|---|---|
| Examine fault-tolerance approaches | Lab 1 and Lab 2 | Compare failure semantics, resilience assumptions, recovery costs and edge cases |
| Examine consistency models | Lab 3 | Predict stale reads and write availability under partition |
| Examine security mechanisms | Lab 4 | Match threats to controls and identify residual risk |
| Enhance reliability | Architect the Fix | Select and justify a strategy against an SLO |

**Source alignment:** Uploaded *Distributed Computing_24MTCSE103.pdf*, page 1 (CO2 and L4) and page 2 (Module 2 topic list). The detailed interactive cases and technical elaborations below are project design choices that extend the listed syllabus topics.

## 2. System Architecture and Technology Stack

### 2.1 Architecture

The application is a single-page client-side React application. A top-level application component owns navigation and progress state. Each lab owns its local simulation state. Progress is serialised to browser `localStorage` whenever it changes.

```text
Browser
└── React SPA (Vite)
    ├── Mission Control / progress
    ├── Lab 1: Fault Classification
    ├── Lab 2: Fault Tolerance
    ├── Lab 3: CAP & Consistency
    ├── Lab 4: Security & CIA
    ├── Architect the Fix
    └── L4 Diagnostic Quiz
         │
         └── localStorage
             ├── XP and level
             ├── completed lab milestones / badges
             └── quiz best score
```

No backend API, remote database, authentication service or network simulation service is used. This makes the project easy to run in a laboratory environment with Node.js and a browser.

### 2.2 Technology stack

| Technology | Role |
|---|---|
| React 18 | Component model, hooks and client-side state |
| Vite | Development server and production bundling |
| Tailwind CSS | Utility-first responsive styling |
| Lucide React | Consistent interface icons |
| Browser localStorage | Persistent learner progress |

### 2.3 State model

Simulation state is local to the relevant lab component. Learner progress is represented by XP, completed milestone identifiers, badge identifiers and the best quiz score. The application writes this object to a versioned localStorage key. Clearing that key resets progress. Since browser storage is local and editable, it is not a trusted assessment record.

## 3. Detailed Simulation Design

### 3.1 Lab 1 — Fault Classification: Crash vs Byzantine

The learner selects the replica count \(N\), fault budget \(f\), fault class and target replica. A crash fault is represented as a non-responsive node. A Byzantine fault is represented as a node that may send a conflicting value. The learner advances a three-stage proposal, vote-exchange and decision trace.

The visualiser displays the classical Byzantine replica-count condition:

\[
N \geq 3f+1
\]

For example, tolerance of \(f=1\) Byzantine replica requires at least \(N=4\) replicas under the classical model. The interface reports whether the selected \(N\) satisfies the configured bound.

**Mechanics and complexity:** Practical Byzantine fault-tolerant protocols use multiple communication phases, commonly including pre-prepare, prepare and commit. All-to-all voting yields message complexity on the order of \(O(N^2)\) per decision in common PBFT-style descriptions. Latency depends on the number of protocol phases and network round-trip delays.

**Trade-offs and edge cases:** Crash faults are omission failures; Byzantine faults include arbitrary behaviour and equivocation. A timeout cannot prove a crash in an asynchronous network because a slow process and a failed process may be indistinguishable. The \(3f+1\) condition is not a complete correctness proof: protocol assumptions concerning authentication, membership, synchrony and quorum rules also matter.

**Implementation limitation:** The app visualises the fault classes and the replica-count bound. It does not implement PBFT messages, cryptographic authentication or formal quorum intersection.

### 3.2 Lab 2 — Proactive vs Reactive Fault Tolerance

A simulated server exposes memory utilisation, rejuvenation interval, uptime estimate and latency. Learners can trigger proactive actions: system rejuvenation, pre-emptive migration and self-healing. Reactive actions include checkpoint-restart, job migration and active/passive replication.

**Proactive approach:** System rejuvenation periodically restarts or refreshes a service before software aging causes failure. Pre-emptive migration moves work away from a threatened resource while it remains available. Self-healing detects known fault conditions and applies a predefined remediation.

**Reactive approach:** Checkpoint-restart restores a saved state after failure. Job migration reschedules work on another worker. Active/passive replication maintains a standby that can take over after failure.

**Trade-offs:** A shorter checkpoint interval reduces the maximum rollback window but increases checkpoint overhead. Synchronous replication can increase write latency; asynchronous replication can lose or expose unreplicated updates during failover. Migration cost depends on state size, available bandwidth and destination capacity. Replicated failover needs fencing or equivalent ownership control to prevent split-brain writes.

**Implementation limitation:** Metrics are deterministic teaching heuristics rather than empirical performance measurements. The app does not model failure distributions, queueing theory, real memory leaks or actual VM migration.

### 3.3 Lab 3 — CAP Theorem and Consistency Spectrum

The datastore contains three logical replicas with a shared integer key. Learners can trigger a network partition, choose CP or AP policy, select a writer, issue writes, read replicas and invoke a simplified anti-entropy repair.

During a partition, a CP policy rejects writes that cannot be safely coordinated. An AP policy accepts writes on the reachable side and permits divergence or stale reads until repair. This illustrates the CAP trade-off: in the presence of a network partition, a service cannot guarantee both linearizable consistency and availability for every request.

The consistency selector explains:

- **Linearizability:** operations appear atomic and respect real-time order.
- **Sequential consistency:** all operations have one total order that preserves each process's program order, but need not preserve real-time order.
- **Causal consistency:** causally related operations are observed in causal order; concurrent operations may be observed differently.
- **Eventual consistency:** replicas converge if updates stop and communication/repair eventually succeeds.

**Trade-offs and edge cases:** AP systems need conflict semantics appropriate to the data type. A last-writer-wins policy can discard updates; commutative operations or CRDT-style designs may reduce conflict. A healed network does not by itself guarantee immediate convergence; anti-entropy, version metadata and conflict resolution are needed.

**Implementation limitation:** This is a deterministic three-replica teaching model, not a distributed database or a complete implementation of any consistency protocol.

### 3.4 Lab 4 — Distributed Security and CIA Triad

The message-passing pipeline models a client, an untrusted network and a service. Learners choose among man-in-the-middle, replay and unauthorised-access scenarios and toggle four defensive controls: encryption, digital signatures/authentication, role-based access control, and auditing/trust management.

| Threat | Main concern | Relevant controls |
|---|---|---|
| Man-in-the-middle | Eavesdropping and message alteration | Authenticated encryption / secure channel, signatures or message authentication |
| Replay | Reuse of a previously valid command | Nonces, sequence numbers or timestamps; authentication and replay-window checks |
| Unauthorised access | Actions beyond a principal's permission | Authentication, RBAC, least privilege and audit |

The CIA panel distinguishes confidentiality, integrity and availability. Encryption protects data confidentiality in transit when correctly deployed, but encryption alone does not establish endpoint identity or prevent all replay. Signatures can support origin authentication and integrity when keys are correctly managed. RBAC limits operations according to roles. Auditing and monitoring support detection, investigation and accountability. Availability additionally requires resilient architecture, rate limiting, redundancy and operational response.

**Edge cases:** Compromised credentials, poor key rotation, weak randomness, clock skew, excessive privileges, denial-of-service, tampered logs and privacy over-collection remain risks. Security requires layered controls and lifecycle management.

**Implementation limitation:** All attacks and defences are simulated as interface state. No real encryption, signatures, access enforcement or network traffic is performed.

## 4. Gamification Pedagogy

### 4.1 XP and levels

Learners earn XP by completing lab milestones, using simulator actions and answering incident-response challenges. Each 100 XP advances a level. Lab completion adds a milestone and badge identifier. Progress persists in localStorage.

### 4.2 Unlockable milestones

The four labs each award a completion milestone. These milestones provide visible progress through the Module 2 topic areas. The design rewards exploration while keeping conceptual correctness in the explanatory feedback.

### 4.3 Architect the Fix

Three incidents require a decision under operational constraints:
1. A partitioned payment cluster where consistency is mandatory and a short write outage is permitted.
2. A memory-leaking worker where pre-emptive migration is possible before exhaustion.
3. A compromised service identity where replay prevention, least privilege and audit evidence are required.

Each scenario provides a short SLO or incident constraint. Learners select a strategy and receive an explanation of why it satisfies or violates the constraints. The task promotes evaluation and justification, consistent with CO2 at L4.

### 4.4 L4 diagnostic

The diagnostic contains six multiple-choice scenario questions with detailed explanations. Topics include the Byzantine replica bound, CAP under partition, fault classification, pre-emptive migration, replay defence and linearizability. The best score is retained locally. A score of four or more earns a completion XP award.

## 5. Testing and Execution Guide

### 5.1 Functional test checklist

| Test | Expected result |
|---|---|
| Change replica count and fault budget | Bound indicator recalculates |
| Inject crash / Byzantine fault | Target node state and protocol trace update |
| Trigger rejuvenation or migration | Synthetic health metrics change |
| Toggle network partition | CP/AP write behaviour differs |
| Read a lagging replica | Stale-read status is displayed |
| Enable security controls | Threat result reflects selected defence requirements |
| Submit incident decision | Rationale and correctness feedback appear |
| Complete lab / quiz | XP, milestones and best score update |
| Reload browser | Saved progress is restored |

### 5.2 Execution prerequisites

- Node.js 18.18 or later (Node.js 20 LTS recommended).
- npm 9 or later.
- Modern desktop browser.

### 5.3 Installation and execution

From the project root:

```bash
npm install
npm run dev
```

Open the Vite development URL, normally `http://localhost:5173`.

Create and preview a production build:

```bash
npm run build
npm run preview
```

### 5.4 Persistence and reset

The application stores progress in the browser key `dc-module2-progress-v1`. To reset a learner's progress, clear that key in the browser's developer tools under Application/Storage → Local Storage. Storage is device/browser-specific and is not synchronised.

## 6. Conclusion

The Distributed Systems Reliability Lab turns the Module 2 syllabus into an interactive learning environment. It supports analysis of crash and Byzantine fault models, proactive and reactive recovery, consistency trade-offs under partition, and security controls mapped to the CIA triad. Incident-response challenges and the L4 diagnostic ask learners to justify choices against constraints rather than memorise isolated definitions.

The application is intentionally self-contained and immediately runnable with Vite. Its main limitation is that it models protocol behaviour conceptually; production evaluation would require validated algorithms, network emulation, fault injection, cryptographic libraries, formal verification and measured workloads. As a teaching artefact, it provides a repeatable foundation for postgraduate discussion and CO2-aligned practice.

## References

1. George Coulouris, Jean Dollimore, Tim Kindberg and Gordon Blair, *Distributed Systems: Concepts and Design*, 5th ed., Pearson Education, 2011.
2. Andrew S. Tanenbaum and Maarten Van Steen, *Distributed Systems: Principles and Paradigms*, 2nd ed., Pearson Education, 2006.
3. Kai Hwang, Jack Dongarra and Geoffrey Fox, *Distributed and Cloud Computing: From Parallel Processing to the Internet of Things*, Morgan Kaufmann, 2012.
4. Ajay D. Kshemkalyani and Mukesh Singhal, *Distributed Computing: Principles, Algorithms, and Systems*, Cambridge University Press, 2008.
5. Course outline: *Distributed Computing*, Subject Code 24MTCSE103, Department of Computer Science and Engineering, uploaded two-page syllabus, Module 2 and CO2.
