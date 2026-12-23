# SecureMini — Flask Login Demo

A small beginner-friendly authentication app with:
- Register / login / logout
- SQLite database
- Werkzeug password hashing (no plaintext passwords)
- Session-based protected dashboard
- Parameterized SQL queries
- Basic CSRF token validation
- HttpOnly and SameSite session cookie settings

## Run locally

### Windows PowerShell
```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

### Linux / Kali
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 and create an account.

## Important
- This is a learning/demo app, not production-ready.
- Set a persistent random `SECRET_KEY` environment variable before deployment.
- Use HTTPS and set `HTTPS_ONLY=1` behind HTTPS.
- Add rate limiting, email verification, password reset, stronger password policy,
  security logging, and production server configuration before real-world use.
- Do not expose Flask's development server to the public internet.
