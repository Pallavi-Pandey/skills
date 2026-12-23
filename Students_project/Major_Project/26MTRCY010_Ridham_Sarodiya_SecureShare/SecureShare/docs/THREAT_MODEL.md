# Threat model — SecureShare

**Scope:** An organisation's local secure file-sharing service. Clients communicate with a Flask server via HTTPS. SQLite contains account records, ciphertext and audit events. This project targets the CIA triad and accountability within a single-node academic implementation.

## Assets and trust boundaries

| Asset | Security requirement |
|---|---|
| User passwords | Confidential; salted bcrypt hashes only |
| File contents | Confidential and integrity protected at rest; accessible only after RBAC/ACL checks |
| File keys and master key | Confidential; unique random data key per file; wrapped using master key |
| JWT signing key and tokens | Confidential; authentic sessions, expiry and revocation |
| Audit history | Integrity, sequencing, deletion detection and privacy |
| TLS private key and certificate | Protect communications; client validates identity |
| ACL records, roles | Integrity; server decides current permissions |
| Service/database availability | Bound upload size; controlled failed logins; backups would be required for recovery |

**Trust boundaries:** Browser/client ↔ HTTPS server; API handler ↔ database; encrypted data ↔ key store; audit database ↔ independently stored signed checkpoint. The browser is untrusted for authorization. Database administrators or local OS users with access to keys are privileged; the application does not defend against complete host compromise.

## Threats and controls

| Threat | Target / impact | Implemented control | Residual risk |
|---|---|---|---|
| Password brute force | Account compromise | bcrypt cost 12; five successive failed attempts lock account for five minutes; alert; reset on success | Distributed guessing, unknown-name rate limiting and denial of service require gateway controls |
| Stolen credentials / password guessing | Confidentiality | Salted bcrypt, 10+ character minimum; 72-byte bcrypt bound | Weak chosen passwords; optional MFA not implemented |
| Replay of expired JWT | Unauthorized access | Signed HS256 token, fixed algorithm, issuer/audience, expiry; role loaded from DB; logout and role changes revoke via token version | Valid stolen bearer token usable until expiry or revocation |
| Broken access control / IDOR | File disclosure | Middleware authenticates all protected API routes; per-file owner/admin/ACL checks; unauthorized file access returns 404 | Admin is intentionally privileged; metadata external access requires OS controls |
| Privilege escalation | Administrative access | Registration forces viewer; server enforces role changes by admin | Compromise of admin credentials |
| Path traversal | Local file disclosure or overwrite | Reject path separators, traversal sequences and unsafe filename syntax; file content stored with UUID in SQLite, not user-derived path | OS-level access out of scope |
| Eavesdropping | Credentials/file disclosure in transit | TLS 1.2 minimum, HTTPS only; generated certificate with SAN; verified local test client | User must validate certificate; self-signed not suitable for public deployment |
| Data theft from database | File disclosure | Random AES-256-GCM key for each payload; master-key wrapping with distinct nonce; UUID-based AAD | Key store compromise; plaintext metadata |
| Ciphertext modification | Modified downloads | GCM authentication tag verified; reject corruption and add alert | Delete/availability attacks possible |
| Audit editing/reordering | Loss of accountability | Canonical HMAC-SHA256 per event includes previous digest, sequence, actor, action, status and subject | HMAC secret compromise |
| Audit deletion incl. last entry | Loss of accountability | Contiguous sequence + chained digests + separate signed count and final digest | Combined rollback of audit database and checkpoint may evade detection |
| Audit privacy leakage | Staff identity exposure | Keyed pseudonym of username, viewer own entries only, omit subject and digest in personal report | Pseudonyms link a user's actions; authorised admin sees more |
| Download abuse | Data exfiltration | 5 downloads in rolling 60 seconds triggers admin alert | Low frequency exfiltration or different accounts |
| Resource exhaustion | Availability | 5 MB upload cap, bounded local prototype; short session lifetime | Single-node SQLite/Flask can be overloaded; rate limiter and replica design needed |
| Session theft/XSS | Token disclosure | Authorization header, memory-only JWT, textContent for UI, restrictive CSP, no cross-origin API | Valid in-memory token can be stolen by compromised client; no hardware-backed storage |

## CIA triad

- **Confidentiality:** authenticated TLS, encrypted BLOBs, least-privilege RBAC and ACL, privacy-safe audit aliases.
- **Integrity:** AES-GCM tag prevents accepting altered ciphertext, HMAC audit chain and signed checkpoint expose edits/deletions; server-side permission and transaction checks.
- **Availability:** account lockout curbs simple brute force, upload limits bound resources; alerting enables response. A single-node implementation does not promise high availability. Service intentionally becomes unavailable if audit integrity fails rather than silently trusting corrupted state.

## Secure deployment improvements

Use production WSGI service/reverse proxy, trusted TLS certificates, rate limiting, SSO or MFA, managed KMS/HSM, credential rotation, disk and metadata encryption, separate write-only/remote audit anchoring, monitoring and recovery rehearsals. Use an independent remote append-only audit destination to protect against host rollback.
