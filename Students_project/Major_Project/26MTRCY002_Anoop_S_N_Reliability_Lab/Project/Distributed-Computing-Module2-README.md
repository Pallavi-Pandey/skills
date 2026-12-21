
# Distributed Systems Reliability Lab — Module 2

A client-side React/Vite teaching workbench for **Distributed Computing (24MTCSE103)**. It covers the Module 2 syllabus and maps activities to **CO2, Bloom's L4**.

## Requirements
- Node.js 18.18+ (Node 20 LTS recommended)
- npm 9+

## Run locally
```bash
npm install
npm run dev
```
Open the local URL printed by Vite (normally http://localhost:5173). For a production build:
```bash
npm run build
npm run preview
```

No backend, API key or database is required. XP, badges, completed lab milestones and quiz best score are stored in browser `localStorage` under `dc-module2-progress-v1`.

## Project structure
```text
distributed-computing-module2/
├── index.html
├── package.json
├── vite.config.js
├── tailwind.config.js
├── postcss.config.js
├── README.md
├── REPORT.md
└── src/
    ├── main.jsx
    ├── App.jsx
    └── index.css
```

## Labs
1. Fault Classification — crash vs Byzantine injection, consensus trace and N ≥ 3f + 1.
2. Fault Tolerance — proactive rejuvenation, pre-emptive migration and self-healing vs checkpoint-restart, job migration and replication.
3. CAP & Consistency — three replicas, partition toggle, CP/AP policy, four consistency models and stale reads.
4. Security & CIA — simulated MITM, replay and unauthorised access with encryption, signatures/authentication, RBAC and audit/trust controls.

Also includes incident-response decisions and a six-question L4 diagnostic.

## Teaching-model caveats
This application is an interactive conceptual model, not a network emulator or production implementation. Its metrics are synthetic heuristics. The Byzantine quorum visual does not implement PBFT; the datastore does not implement a real consistency protocol; the security panel does not provide cryptographic protection. Do not use it to secure systems or benchmark deployments.

## Reset local progress
In browser developer tools, clear the `localStorage` key `dc-module2-progress-v1` for this site.
