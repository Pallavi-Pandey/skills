# My Todo App

**Student:** Ridham Sarodiya | **USN:** 26MTRCY010 | M.Tech Cybersecurity

A local Flask task manager with registration, username-based login, password hashing, private per-user tasks, and CRUD operations.

## Setup (Windows PowerShell)

From the ToDoApp directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000. Register a new account. Passwords require 8-16 characters, uppercase, lowercase, digit, special character and no whitespace. Registration also collects an email; login uses a username. A fresh credentials.db is created at first execution. Do not commit this database. After logout, wait 10 seconds before logging back in with the same username. If the countdown button does not re-enable automatically, refresh the login page once the interval has elapsed; the server enforces the cooldown.

## Submission copy

Original source and interface retained. For portability and public-repository hygiene, the Static folder is named static, the hard-coded Flask secret was replaced with TODO_SECRET_KEY or a process-local random fallback, and debug mode was disabled. The source database and VENV are intentionally excluded. This is a local educational prototype; no HTTPS, CSRF protection, centralized cooldown persistence or replication is implemented.
