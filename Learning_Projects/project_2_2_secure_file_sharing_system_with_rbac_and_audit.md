# Project 2.2: Secure File Sharing System with RBAC and Audit

> **Module 2 — Fault Tolerance and Security in Distributed Systems**

**Level:** Intermediate | **Time:** 12–15 hours | **Stack:** Python, Flask or FastAPI, `cryptography`, `bcrypt`, `PyJWT`

**Problem Statement**
Build a file-sharing service for an organisation that protects all three goals of the CIA triad. Users authenticate, receive role-based permissions, upload files that are encrypted at rest, and download them over TLS. Every action is written to a tamper-evident audit log that the system can check for alterations.

**Features**
- Registration and login with salted, hashed passwords (bcrypt) and JWT session tokens; optional TOTP two-factor authentication.
- Roles `admin`, `editor` and `viewer`, plus per-file sharing with named users (RBAC + ACL).
- AES-GCM encryption at rest, with a separate key per file wrapped by a master key.
- HTTPS using a self-signed certificate (TLS).
- An HMAC-chained audit log: each entry includes the hash of the previous entry.
- Monitoring: lock the account after 5 failed logins, and flag unusual downloads.
- Privacy: the audit log stores a hashed or masked username for viewer-level reports.

**Requirements**
- Plaintext passwords and plaintext files are never stored.
- Every API call checks authorization on the server, never only on the client.
- A `verify-audit` command detects any edited or deleted log entry.
- Show defences against at least 3 threats from the threat model: brute force, replay of an expired token, and path traversal.

**Steps**
1. Write a threat model listing assets, threats and controls.
2. Build user registration and login with bcrypt and JWT.
3. Add roles and the per-file ACL, with an authorization middleware.
4. Add encrypted upload and download (AES-GCM).
5. Enable TLS and confirm in Wireshark that the traffic is unreadable.
6. Build the HMAC-chained audit log and the verifier.
7. Add the lockout and alerting rules, then run the attack scenarios and record the results.

**Deliverables:** Source code, the threat model, attack-and-defence screenshots, and a demonstration of the audit verifier catching a tampered entry.

**Concepts:** [04 CIA Triad](../module_2/theory/04_the_cia_triad.md) through [13 Auditing & Monitoring](../module_2/theory/13_auditing_and_monitoring.md)
