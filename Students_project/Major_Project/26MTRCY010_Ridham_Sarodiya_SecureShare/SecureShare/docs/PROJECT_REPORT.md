# Project report — SecureShare
**Project 2.2: Secure File Sharing System with RBAC and Audit**  
Module 2: Fault Tolerance and Security in Distributed Systems

## Problem statement
Organisations need to share files with authorized staff while avoiding credential theft, disclosure, tampering and untraceable actions. SecureShare is a client-server file sharing prototype that combines access control, file encryption, authenticated communication and verifiable accountability in one system.

## Objectives
- Implement password-based authentication using salted bcrypt and signed expiring JWTs.
- Enforce role-based permission and per-file allow lists on the server.
- Encrypt file data with independent AES-256-GCM keys and wrap each key with a local master key.
- Protect network traffic using TLS.
- Build a tamper-evident HMAC-linked audit trail with signed external-to-database checkpoint.
- Detect brute-force attempts and unusual download activity, maintaining pseudonymous user-level audit reports.
- Demonstrate the required defences and reproduce the audit verification tests.

## Architecture

```text
               CLIENTS (admin / editor / viewer)
                  Browser HTML CSS JavaScript
                              |
                  HTTPS (TLS, loopback demo)
                              |
             +----------------v----------------+
             | Flask API + auth middleware    |
             | bcrypt / JWT / role / ACL       |
             +----------+--------------+-------+
                        |              |
                  File service     Monitor + Audit
                    AES-GCM       HMAC chain/alerts
                        |              |
               +--------v--------------v-------+
               | SQLite                        |
               | Ciphertext + wrapped data keys|
               | Users, ACL, alerts, audit     |
               +-------------------------------+
                        ^              ^
                 local master key   signed checkpoint
                 (key store)        (separate file)
```

The application serves independent client requests through a centralized server. Concurrent API transactions are serialized by SQLite's write lock to preserve audit ordering and ensure authorization reads are consistent with modifications. It demonstrates distributed client-server security, not a multi-node replicated storage platform.

## Components

1. **Authentication:** A registration request is validated and stored as a bcrypt password hash with an embedded random salt. Login checks the password and account lockout, then issues an HS256 JWT valid for 15 minutes. Middleware checks the JWT's signature, issuer, audience, expiration, current user record, token version and account lock status.
2. **Authorization:** RBAC sets the broad actions allowed by role; ACL rows identify specific users allowed to download each file. The server checks current role and ownership/ACL on each protected request. The frontend merely displays permitted actions; it is not a security boundary.
3. **Envelope encryption:** Each upload receives a UUID and a random 256-bit file key, and independently generated 96-bit payload/wrapping nonces. AES-GCM encrypts file bytes (authentication tag included), and the master key wraps the data key. The UUID is included in associated data to bind encrypted material to its file. SQLite stores ciphertext, nonces, and wrapped key; it does not store the raw key or plaintext file payload. Download unwraps the key and decrypts only after authorization.
4. **Audit:** The audit body includes sequence number, UTC time, pseudonymous actor, endpoint action, HTTP status, subject, and previous entry hash. Canonical JSON is HMAC-SHA256 authenticated. The separate checkpoint signs the number of entries and final digest to detect truncation. API transactions and their audit entries commit in one database transaction; the checkpoint is updated while the database write lock is held. Failure between the two persistent writes causes a deliberate fail-closed integrity mismatch. Never repair it by blindly rewriting the checkpoint.
5. **Detection:** Five consecutive failed logins lock a known account for five minutes and revoke prior tokens. An admin can investigate and unlock. Five successful downloads in a rolling 60-second window create an alert. AES-GCM authentication failure also creates a file-integrity alert.
6. **Privacy:** Audit aliases are keyed HMAC pseudonyms rather than plaintext usernames. Admin sees organization-wide events and hashes; others see only their own alias and status/action/time.

## Runtime entities

| Entity | Important fields | Purpose |
|---|---|---|
| users | id, username, password_hash, role, failed_logins, locked_until, token_version | Identity and authorization |
| files | id, name, owner, size, ciphertext, nonce, wrap_nonce, wrapped_key | Encrypted file payload and metadata |
| acl | file_id, user_id | Named-user download permissions |
| audit | seq, timestamp, actor, action, status, subject, previous, entry_hash | HMAC chain |
| downloads | user_id, file_id, timestamp | Monitoring window |
| alerts | timestamp, actor, kind, detail | Security events |

## Demonstration results
See the included `evidence/test_results.txt` and `evidence/test_results.json` for the actual recorded test results. `tests/run_demo.py` generates a fresh disposable data directory, executes tests against real TLS endpoints, verifies cryptographic storage and runs the CLI against independent tampered copies. Results are actual HTTP statuses, integrity checks and command output, not claimed simulations of Wireshark.

## Fault tolerance and security discussion
SQLite transactions prevent partial file/ACL/audit updates in ordinary application failures, and database write serialization prevents concurrent audit-chain forks. Integrity failures are handled fail-closed. Account unlock and restart support straightforward recovery, but this implementation is single-node and cannot survive host failure without a trusted backup. A production system should safely back up the DB, key store and matching audit head together, use external immutable anchoring, redundant storage and tested recovery, and isolate key storage.

## Conclusion
SecureShare demonstrates confidentiality, integrity, controlled access, accountability and basic availability safeguards in a distributed client-server file-sharing environment. It is a local academic demonstration; production hardening remains explicitly out of scope.
