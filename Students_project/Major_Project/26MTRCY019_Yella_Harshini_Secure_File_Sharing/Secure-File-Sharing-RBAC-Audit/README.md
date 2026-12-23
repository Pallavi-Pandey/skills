# Secure File Sharing System with RBAC and Audit

A small Flask + SQLite learning project implementing authentication, role-based access control, per-file sharing, and audit trails.

## Roles
- **Admin**: access all files, manage user roles, view audit log.
- **Uploader**: upload files; share/revoke access to files they own; download owned/shared files.
- **Viewer**: download files explicitly shared with them (and files they own).

New registrations receive the `viewer` role. An administrator can promote users.

## Features
- Password hashing using Werkzeug PBKDF2
- SQLite persistence and foreign-key constraints
- Role checks on protected endpoints
- Per-file sharing and revocation
- SHA-256 file integrity fingerprint recorded at upload
- Audit entries for login/logout/upload/download/share/revoke/denied access/role changes
- Filename sanitization, allowlist, 16 MB upload cap, randomized stored names
- Access-denied downloads return 404 to avoid exposing file existence

## Run (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = "replace-with-a-long-random-secret"
$env:BOOTSTRAP_ADMIN_PASSWORD = "Choose-A-Strong-Password!"
python app.py
```

## Run (Linux/macOS)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export BOOTSTRAP_ADMIN_PASSWORD='Choose-A-Strong-Password!'
python app.py
```

Open http://127.0.0.1:5000. Bootstrap admin username defaults to `admin`; password defaults to `AdminChange123!` if no environment variable is set. **Set `BOOTSTRAP_ADMIN_PASSWORD` before first run and change the default for any real deployment.** If a database already exists, changing that variable does not rotate the existing password.

## Demo flow
1. Sign in as admin.
2. Register two normal users in separate browser sessions.
3. Admin → Manage Users: promote one to `uploader`.
4. Sign in as uploader, upload a permitted test file.
5. Share it with the other user from the dashboard.
6. Sign in as viewer and download the shared file.
7. Revoke access as owner and verify download is denied.
8. Admin → Audit Log to show event records.

## Limitations / production hardening
This is an educational starter, not production-ready. Before deployment add CSRF protection, rate limiting, secure cookie settings, HTTPS, malware scanning, storage outside web root, key/secret management, pagination and stronger admin bootstrap controls. The development server and `debug=True` must not be used in production.
