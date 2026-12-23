# Daily Activity Tracker

A beginner-friendly full-stack daily to-do tracker built with **Python Flask**, **SQLite**, HTML, CSS and JavaScript.

## Features
- Add daily activities with category and notes
- Select a date and view that day's activities
- Mark activities complete / pending
- Edit and delete activities
- Daily total, completed and pending counters
- Data is saved locally in `activities.db`

## Run in VS Code (Windows)
1. Extract this ZIP file.
2. Open VS Code → **File → Open Folder** → select the extracted `daily_activity_tracker` folder.
3. Open **Terminal → New Terminal**.
4. Run these commands one at a time:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py app.py
```

5. If PowerShell blocks activation, use Command Prompt terminal instead and run:
   ` .venv\Scripts\activate.bat `
   Then run `py -m pip install -r requirements.txt` and `py app.py`.
6. Open the URL shown in the terminal: **http://127.0.0.1:5000**

Keep the terminal running while using the app. Press `Ctrl + C` in the terminal to stop it.

## Project structure
- `app.py` — Flask backend and REST API
- `templates/index.html` — page structure
- `static/style.css` — frontend styling
- `static/app.js` — frontend interactions and API calls
- `activities.db` — created automatically when the app runs; stores your tasks

## API endpoints
- `GET /api/activities?date=YYYY-MM-DD`
- `POST /api/activities`
- `PATCH /api/activities/<id>`
- `DELETE /api/activities/<id>`
- `GET /api/summary?date=YYYY-MM-DD`

This is a local learning project and does not include user accounts or cloud sync.
