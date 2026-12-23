# 🛡️ PatchGate

### Secure Release Gate for Software Updates

<p align="center">
  <strong>Verify. Approve. Release. Audit.</strong>
</p>

<p align="center">
  A security-focused software release management system that ensures only authenticated, authorized, digitally signed, verified and approved updates enter a controlled release.
</p>

<p align="center">
  <a href="https://patchgate-app-cyril.azurewebsites.net">Live Application</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#security-controls">Security Controls</a> ·
  <a href="#verification-results">Testing Evidence</a>
</p>

<p align="center">
  <img src="assets/screenshots/02-authentication-mfa.png" alt="PatchGate authentication and MFA interface" width="850">
</p>

<p align="center">
  <em>PatchGate authentication and multi-factor verification interface.</em>
</p>

> **Project scope:** Academic security simulation using simulated builds and simulated devices. No real software updates are distributed.

## Project overview

PatchGate implements a secure release workflow that combines digital signatures, role-based access control, multi-factor authentication, controlled rollout policies and tamper-evident audit logging.

The system is designed around four roles:

| Role | Responsibility |
|---|---|
| Developer | Uploads digitally signed software builds |
| Approver | Reviews builds and authorizes controlled rollouts |
| App User | Accesses only their assigned simulated devices |
| Auditor | Reviews security events and verifies audit integrity |

## Release pipeline

```mermaid
flowchart LR
    A["Authentication & MFA"] --> B["Signed Build Upload"]
    B --> C["Signature & Integrity Verification"]
    C --> D["Approval by Authorized User"]
    D --> E["Controlled Rollout ≤ 10%"]
    E --> F["Simulated Devices"]
    F --> G["Tamper-Evident Audit Chain"]
```

> **Release principle:** Every stage is subject to authorization and policy enforcement. Failed checks are denied and recorded in the audit trail.

## Technology stack

- **Backend:** Python, FastAPI
- **Frontend:** HTML, CSS, JavaScript
- **Cryptography:** Ed25519 digital signatures, SHA-256
- **Authentication:** JWT, Argon2id, TOTP MFA, Fernet
- **Database:** Azure SQL Database
- **Cloud hosting:** Microsoft Azure App Service
- **Artifact storage:** Azure Blob Storage
- **Secrets management:** Azure Key Vault
- **Testing:** Pytest and custom attack simulations

## Architecture

PatchGate uses a FastAPI application hosted on Azure App Service, Azure SQL Database for persistent application records, private Azure Blob Storage for build artifacts and Azure Key Vault for secret management.

```mermaid
flowchart TB
    U["Users and Role-Based Browser Interface"]
    APP["Azure App Service<br/>FastAPI Backend"]
    SQL[("Azure SQL Database")]
    BLOB[("Private Azure Blob Storage")]
    KV["Azure Key Vault"]
    MI["Azure Managed Identity"]

    U --> APP
    APP --> SQL
    APP --> BLOB
    APP --> KV
    MI -. "Passwordless service access" .-> SQL
    MI -. "Authorized access" .-> BLOB
    MI -. "Secret access" .-> KV
```

## Role-based interface previews

The following images illustrate the four role-specific interface layouts designed for PatchGate.

<p align="center">
  <img src="assets/screenshots/preview-developer-no-backend.png" width="48%" alt="Developer interface preview">
  <img src="assets/screenshots/preview-approver-no-backend.png" width="48%" alt="Approver interface preview">
</p>

<p align="center">
  <img src="assets/screenshots/preview-owner-no-backend.png" width="48%" alt="App User interface preview">
  <img src="assets/screenshots/preview-auditor-no-backend.png" width="48%" alt="Auditor interface preview">
</p>

These are interface previews without backend integration. Functional operations are demonstrated separately through the application and testing evidence.

## Security controls

- Ed25519 signature verification before accepting builds.
- Trusted developer public keys.
- Version monotonicity and downgrade prevention.
- Developer self-approval prevention.
- MFA-protected approval operations.
- Maximum 10% controlled rollout.
- Device-owner-only access.
- Auditor read-only permissions.
- Fail-closed audit logging.
- SHA-256 hash-chained audit records.
- Authentication lockout and TOTP replay prevention.
- Azure managed identity for supported cloud service access.

## Azure deployment

**Live application:** https://patchgate-app-cyril.azurewebsites.net

## Quick start (Windows CMD)

```bat
cd /d path\to\PatchGate
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
Edit `.env` and set the two secrets (the generation commands are in the file), then:

```bat
python -m scripts.seed
uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Swagger UI: http://127.0.0.1:8000/docs   Health: http://127.0.0.1:8000/health

> Run **one** worker process: the audit hash-chain lock is per-process.

If you keep your existing `patchgate.db`, delete it first (or add the new columns) — the schema gained
`users.last_totp_step`, `users.failed_attempts`, `users.locked_until`, `users.public_key_pem`,
`builds.*` columns, and the audit hash-chain fields.

## Tests and attack simulations

```bat
pytest -v                       # policy, crypto, API, auth/MFA, audit tests
python -m attacks.run_attacks   # 17 attack simulations -> evidence\logs\attack_results.{json,md}
```

## The five core rules

| Endpoint | Rule | Enforced in |
|---|---|---|
| `POST /builds` | Signed by the uploader's trusted key; version > current | `build_routes.upload_build` → `policy_engine` |
| `POST /builds/{id}/approve` | Approver ≠ uploader; build must be PENDING; stored file re-hashed | `build_routes._decide_build` |
| `POST /rollouts` | Build APPROVED; 0 < percentage ≤ 10; releaser ≠ uploader | `rollout_routes.create_rollout` |
| `GET /devices/{id}` | Caller must own the device (missing = foreign, no enumeration) | `device_routes.get_device` |
| `GET /audit/report` | Auditor read-only; POST/PUT/PATCH/DELETE always denied | `audit_routes` |

Also: `POST /builds/{id}/reject`, `GET /builds`, `GET /builds/{id}`, `GET /rollouts`, `POST/GET /devices`,
`POST /auth/login`, `POST /auth/mfa/enroll`, `POST /auth/mfa/confirm`.

## Typical flow

1. Developer signs a build: `python -m scripts.sign_build --key keys\alice_private.pem --developer alice --version 1.1.0 --artifact build.bin > upload.json`
2. `POST /builds` with that JSON (Bearer token from `/auth/login`).
3. Approver (MFA) calls `POST /builds/{id}/approve`.
4. Approver calls `POST /rollouts` with `{"build_id": 1, "percentage": 10}`.
5. Auditor calls `GET /audit/report` — every ALLOW and DENY, plus `chain.valid`.

The signed message is canonical JSON of `{artifact_sha256, developer, version}` (Ed25519), so changing the
file, the version or the claimed developer invalidates the signature.

## Design decisions

- **One policy function** (`policy_engine.evaluate`): explicit denies → role (+MFA) → resource state → allow; default deny.
- **Fail-closed audit**: every decision is written before it is enforced; if the write fails the request returns 503.
  State changes and their audit event commit in a single transaction.
- **Tamper-evident audit**: SQLite triggers block UPDATE/DELETE; each event also carries a SHA-256 hash chain,
  so rewriting history (e.g. by a DB admin who drops the triggers) is detected by `/audit/report`.
- **Token claims are never trusted**: role and active state are read from the DB on every request; mismatches are denied as tampering. Algorithm is pinned (no `alg=none`).
- **Auth hardening**: Argon2id, 15-min JWTs, lockout after 5 failures, one-time TOTP codes (replay-proof), TOTP secrets encrypted at rest (Fernet), re-enrolment of MFA blocked, uniform error for unknown user vs wrong password.
- **Trusted keys are admin-registered** (`scripts/register_key.py` / `seed.py`); the API has no endpoint to add a signing key.

## Status

### Completed: Local implementation

- Role-based access control with deny-first policy enforcement.
- Ed25519 digital signatures and trusted developer public keys.
- Signed build verification, artifact integrity checks and downgrade prevention.
- Password hashing, JWT authentication, account lockout and TOTP-based MFA.
- MFA tested using an authenticator application.
- Build approval with protection against developer self-approval.
- Controlled rollout with a maximum 10% deployment limit.
- Device registration and owner-only device access.
- Append-only, hash-chained audit logging with tamper detection.
- Browser interface integrated with the local FastAPI backend.
- Developer, Approver, App User and Auditor dashboards.
- Real audit report retrieval and read-only enforcement.

### Azure cloud deployment

PatchGate is deployed using Microsoft Azure services.

| Azure service | Purpose |
|---|---|
| Azure App Service | Hosts the FastAPI application and web interface |
| Azure SQL Database | Stores application data and audit records |
| Azure Blob Storage | Stores build artifacts in a private container |
| Azure Key Vault | Protects application secrets |
| Azure Managed Identity | Enables passwordless service-to-service authentication |

**Live application:** https://patchgate-app-cyril.azurewebsites.net

The deployed application was verified through its health endpoint and homepage. HTTP responses and security headers were checked after deployment.

### Verification results

**Local testing**
- Automated test suite: 68 passed.
- Application attack simulations: 17/17 blocked.
- Auditor modification attempt: blocked with HTTP 403.
- Audit hash-chain integrity: verified.
- Frontend JavaScript syntax: checked.
- Local application and API: tested.

**Azure deployment checks**
- ZIP deployment completed successfully.
- Health endpoint returned HTTP 200 during verification.
- Homepage returned HTTP 200.
- Security response headers were checked.

Local automated testing and Azure deployment smoke tests are reported separately.

### Screenshots and evidence

Screenshots are available in `assets/screenshots/`.

| Screenshot | Description |
|---|---|
| `02-authentication-mfa.png` | Authentication and MFA interface |
| `preview-developer-no-backend.png` | Developer interface preview |
| `preview-approver-no-backend.png` | Approver interface preview |
| `preview-owner-no-backend.png` | App User interface preview |
| `preview-auditor-no-backend.png` | Auditor interface preview |

The four role preview images illustrate the interface design. They are not evidence of live backend operations.

### Project scope and limitations

PatchGate is an academic security simulation. It uses simulated builds and devices and does not distribute real software updates.

- Email notifications and Mailtrap integration are excluded.
- MFA uses authenticator-app TOTP.
- Developer signing private keys remain locally managed.
- Azure Managed Identity is used for supported service-to-service access.
- The application demonstrates secure release approval, controlled rollout and tamper-evident audit logging within an academic simulation environment.