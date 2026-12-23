# Secure To-Do List App

A web-based task manager built with Python, Flask and SQLite.

## Features
- Registration and login; passwords stored as salted hashes
- Each user sees and changes only their own tasks
- CSRF tokens on every form, limit on failed logins, security headers
- Add, edit and delete tasks
- Mark tasks done or not done
- Priority (High, Medium, Low) and optional due date; overdue dates shown in red
- Filter by All, Pending or Done
- Tasks are saved in a local database

## Run
    python -m venv venv
    venv\Scripts\activate        # Windows
    source venv/bin/activate     # Linux / macOS
    pip install -r requirements.txt
    python main.py

Set the `SECRET_KEY` environment variable to keep logins across restarts.
This uses Flask's development server, so run it locally only.

Open http://127.0.0.1:5000

## Test
    python -m unittest discover tests
