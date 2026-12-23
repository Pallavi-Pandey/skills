# SecureShare
**Project 2.2 — Secure File Sharing System with RBAC and Audit**  
Module 2 — Fault Tolerance and Security in Distributed Systems  
M.Tech Cybersecurity | Local academic demonstration

A complete Python Flask web service with browser interface, SQLite persistence, bcrypt, JWT, AES-256-GCM envelope encryption, TLS, RBAC/ACL, account lockout, unusual-download alerts, privacy-preserving audit reports and an HMAC audit-chain verifier.

## 1. Run on Windows (PowerShell)

Prerequisites: Python 3.11 or later (3.12 tested), an internet connection for the initial package installation, and a modern browser. No cloud account or MySQL is needed.

1. Extract the ZIP into a normal folder. Open the extracted **SecureShare** folder in VS Code or Antigravity.
2. Open a terminal in that folder (the same folder as `app.py`).
3. Create a virtual environment and install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   These commands work without activating the environment or changing PowerShell's execution policy.

4. Initialize the database, cryptographic keys, and TLS certificate.

   ```powershell
   .\.venv\Scripts\python.exe app.py init
   ```

   Enter and confirm a **new password** (at least 10 characters, at most 72 UTF-8 bytes). The terminal does not echo the password. The default administrator username is `admin`. No default password is provided. Initialization refuses to overwrite an existing data directory.

5. Start the service.

   ```powershell
   .\.venv\Scripts\python.exe app.py serve
   ```

6. Open **https://localhost:5443** in your browser. The certificate is self-signed for this local exercise. Check that you are on the correct localhost address and that the certificate is the one generated at `data/tls-cert.pem`. Your browser may display a warning; for this isolated lab only, proceed after confirming the certificate. Do not ignore certificate warnings on real websites or send real confidential data to this demonstration system.

7. Log in with the administrator account created in step 4. To stop the server, press **Ctrl+C**.

Alternative (macOS/Linux):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py init
.venv/bin/python app.py serve
```

## 2. Use the application

1. Sign out of admin. Register `editor1` and `viewer1` using your own demonstration passwords. Registration always creates **viewer** accounts.
2. Sign in as admin, open **User management**, change editor1's role to editor. Leave viewer1 as viewer.
3. Sign out and log in as editor1. Upload a small test file (up to 5 MB). Use a simple filename such as `project-notes.txt`.
4. Open **Share**, enter viewer1, and grant access.
5. Sign in as viewer1 in a different browser or private window. Download the shared file. Viewer has no upload or sharing controls.
6. From the editor account, revoke viewer1's permission. Viewer1 can no longer list or download the file.
7. Admin can see all files, manage user roles, inspect the audit trail, verify the chain, and review security alerts. Viewer/editor only see their own pseudonymous audit events.

### Roles

| Operation | Admin | Editor | Viewer |
|---|---|---|---|
| Register new account | Public registration always creates viewer | Same | Same |
| Upload | Yes | Yes | No |
| List/download | All files | Own or explicitly shared files | Explicitly shared or previously owned files |
| Grant/revoke ACL | Any file | Own files only | No |
| Delete | Any file | Own files only | No |
| Organisation audit, alerts and verification | Yes | No | No |
| Own masked audit | Yes (organisation scope) | Yes | Yes |
| Manage roles/unlock accounts | Yes | No | No |

## 3. Run the tests

In a second PowerShell terminal in the project folder:

```powershell
.\.venv\Scripts\python.exe tests/run_demo.py
```

This runs the complete HTTPS integration scenario against a temporary isolated instance, generates `evidence/test_results.txt`, `test_results.json` and `TLS_wire_observation.txt`, and removes its temporary test database afterwards. It never edits your running system's data. It uses a randomly selected local port and authenticates the generated self-signed certificate.

Optionally regenerate the actual browser screenshots and attack-results screenshots:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests/run_demo.py --screenshots
```

To run the smaller cryptographic tests independently:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## 4. Audit verifier

After some actions, run this in another terminal:

```powershell
.\.venv\Scripts\python.exe app.py verify-audit
```

Expected: `PASS: Verified N entries; chain and checkpoint match`. Exit code 0 means the log is intact, exit code 1 indicates failure. Admin can also use the **Verify integrity** button.

For a safe tampering demonstration run `tests/run_demo.py`. It makes copies of the demo database and separately edits a row, deletes an interior row, and deletes the final row; it shows the verifier returning FAIL. **Do not tamper with your actual database.**

## 5. Wireshark evidence (perform on your own Windows laptop)

See [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) for capture instructions. The supplied test runner captures genuine encrypted TCP payload bytes with a TLS relay and checks that the file marker and JWT are not visible. It is not a Wireshark packet capture. A Wireshark screenshot must be taken on a computer that has Wireshark and access to its loopback capture interface.

## Project structure

```text
SecureShare/
  app.py                 Flask API, routes, authorization, web server, CLI
  database.py            SQLite schema, database initialization
  security.py            bcrypt, JWT, AES-GCM, TLS certificate, audit chain
  requirements.txt       Python dependencies
  requirements-dev.txt   Optional screenshot dependency
  templates/index.html  Login, dashboard and management pages
  static/style.css       Responsive web interface
  static/app.js          Frontend calling authenticated API
  tests/run_demo.py      End-to-end HTTPS attack/defence and audit tests
  tests/test_crypto.py   Focused automated cryptography tests
  docs/THREAT_MODEL.md   Assets, risks, controls and residual risks
  docs/PROJECT_REPORT.md Architecture, requirements and design
  docs/DEMO_GUIDE.md     Lab steps, screenshots and explanation
  docs/API.md            API endpoints and authorization
  evidence/              Actual recorded test outputs and screenshots
  data/                  Generated locally after initialization (not distributed)
```

## Important limitations

- This is an intermediate-level academic prototype, not a production or Internet-facing file-storage platform.
- Runs at loopback `127.0.0.1` via the Flask development server; SQLite is centralized. There are no replicas, load balancers or high-availability guarantees. Upload size is capped at 5 MB.
- Local runtime files include the SQLite database, local cryptographic keys, TLS private key and signed audit head. Restrict the data directory to the service account. Never share keys, commit them to Git, or include them in a submission ZIP.
- The audit verifier detects changes/deletions under the assumption that the secret keys and separate signed checkpoint remain trusted. Coordinated rollback of both database and checkpoint, or full key compromise, can defeat a local design. If there is an interrupted commit between the audit checkpoint and DB, the service fails closed; investigate and restore a trusted consistent backup. Do not reset the checkpoint to silence a failure.
- Filename/size/owner/ACL metadata is not encrypted; file payloads and wrapped file keys are. The browser receives decrypted bytes after authorized download. Plaintext is held transiently in process memory and client files; the service does not persist plaintext file payloads.
- JWT is held only in browser memory. A valid stolen bearer token can still be replayed until expiry/revocation. Optional TOTP is not implemented.
- Lockout can itself be abused for denial of service. Monitoring uses a simple threshold, not an ML anomaly detector.
