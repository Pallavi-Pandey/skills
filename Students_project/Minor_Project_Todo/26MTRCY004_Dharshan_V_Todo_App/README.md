# Secure Task Manager

A small Flask + SQLite to-do application designed as a security-focused academic project. The interface is intentionally minimal; the emphasis is on server-side controls.

## Features and security controls

- User registration and login with Werkzeug password hashing (PBKDF2).
- Per-user task isolation: every task read/update/delete query includes the authenticated user ID.
- CSRF protection on all state-changing forms using Flask-WTF.
- Login and registration rate limits using Flask-Limiter.
- Parameterized SQL queries and SQLite foreign-key constraints.
- Server-side validation and request-size limit.
- Session renewal on login and logout; HttpOnly and SameSite cookie settings.
- Content Security Policy, clickjacking protection, MIME-sniffing protection, referrer policy, permissions policy, and no-store caching.
- No task content is rendered as trusted HTML; Jinja autoescaping is enabled.

## Requirements

- Python 3.10 or newer
- Windows, macOS, or Linux

## Run on Windows (PowerShell / CMD)

```bat
cd secure_todo
py -m venv .venv
.venv\\Scripts\\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create a strong secret key and set it for this terminal session:

```bat
python -c "import secrets; print(secrets.token_hex(32))"
set SECRET_KEY=PASTE_THE_GENERATED_VALUE_HERE
```

Run:

```bat
python app.py
```

Open http://127.0.0.1:5000

## Run on macOS / Linux

```bash
cd secure_todo
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python app.py
```

## Important production notes

- The built-in Flask server is for local development/demo only. Do not expose it directly to the internet.
- For HTTPS deployment, set `COOKIE_SECURE=1` and run behind a correctly configured production WSGI server and TLS reverse proxy.
- Replace the in-memory rate-limit store with Redis or another shared persistent store in production.
- Store secrets in environment variables or a secret manager; never commit `.env` or real secrets.
- Back up `todo.sqlite3` securely and restrict filesystem permissions.
- Add account recovery, email verification, MFA, monitoring, and automated backup before real-world deployment.

## Suggested security demonstration

1. Register two accounts and create tasks in both.
2. Confirm each account only sees its own tasks.
3. Try submitting a state-changing form without its CSRF token (should be rejected).
4. Submit repeated login attempts (rate limiting should eventually return HTTP 429).
5. Inspect response headers in browser DevTools / Network.
6. Try entering HTML such as `<script>alert(1)</script>` in a task title; it should display as text, not execute.

## Database reset

Stop the server and delete `todo.sqlite3`. It will be recreated on next start. This deletes all local accounts and tasks.
