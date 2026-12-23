# TaskFlow | Personal task planner

One private local workspace. No account, external API, JavaScript, Node.js, or cloud subscription is needed. Use trusted data on your own computer. Anyone able to reach the URL can change the shared board. Do not expose it to the internet.

## macOS quick start
Install Python 3.12. Extract TaskFlow.zip and open a terminal inside TaskFlow, where app.py is located.

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m unittest -v
    python app.py

Open http://127.0.0.1:5051/ and select New task. Press Control+C to stop.
To see six fictional tasks, run **python demo.py** before starting the app. It refuses to overwrite an existing board. Skip that command for a clean workspace.

Next launch: activate the same environment and run python app.py. If port 5051 is busy use python -m flask --app app run --port 5052 instead and open port 5052.

## Short walkthrough
1. Create a task called "Submit report" under Coursework with High priority, today's due date, Weekly repeat and two separate checklist lines.
2. Click Start. Done remains disabled until the last checklist item is checked. Click Edit to change the title or add a step. A leading [x] marks a completed step.
3. Click Done. The old card stays in Done, and a new occurrence appears under To do with a reset checklist. Reopening and finishing the original again will not duplicate an existing successor. Edit the new occurrence to change the series. Set Repeat to Never to end it.
4. Today includes overdue work. Upcoming shows future open tasks. Undated tasks stay on the Board. Filter by project and priority or search in titles, projects, notes and steps. Results are sorted by deadline then priority, with undated work last. The top counters always cover the full workspace.
5. Move a task to Trash. Restore it or expand Delete forever and explicitly confirm removal. CSV export includes all non-trashed tasks, regardless of filters. It is a spreadsheet snapshot, not a database backup.
6. To demonstrate conflict detection, open the same task's edit form in two tabs. Save one, then submit the older form. The app rejects the outdated form with HTTP 409. Reload before reapplying your edits.

## Data and logic
app.py handles requests and checks inputs. The schema.sql file defines task and settings. Jinja templates render each response using static/style.css. A write transaction checks the record revision, applies the change and creates a follow-up if required. A unique previous-task ID prevents duplicate successors. Repeats use the original due date and skip missed intervals. There is no background scheduler or push notification.
Dates default to Asia/Kolkata. Override APP_TIMEZONE with a valid IANA time zone. SQLite uses instance/tasks.db locally, or /data/tasks.db when /data is writable. Override APP_DB with a writable database path if desired. Stop the app and copy the database file for a backup. Keep private databases out of submissions. Forms contain a workspace token. This is not user authentication.

## Optional Docker Desktop
Run these in the full source folder.

    docker build -t taskflow:local .
    docker run --rm --name taskflow -p 127.0.0.1:5051:5000 -v taskflow-data:/data taskflow:local

Stop the local Python app first if it uses the same port. The named Docker volume keeps its own data separate from the local database.

## Optional MiniCloud deployment
Upload TaskFlow-MiniCloud.zip directly to MiniCloud, select Persistent app, give it a unique name and click Deploy. The archive has app.py and requirements.txt at its root. Use the corrected MiniCloud runtime.py. Choose a single persistent instance to retain the /data database. Deleting the deployment deletes that volume. No external Dockerfile is needed for this ZIP. To rebuild from the source directory:

    python package_app.py

The standalone archive is intended for source review. Upload only the smaller archive to MiniCloud. The app uses relative paths so the proxy URL works. Keep only trusted apps on the same proxy origin.

## Verification scope
test_app.py uses disposable SQLite databases. The supplied test log records eight passing tests. Browser checks also exercised creation, completion, recurrence and trash through the MiniCloud proxy with a real Flask server and a temporary routing record at two viewport widths. A live Docker image build and volume restart were not run in the development workspace.
