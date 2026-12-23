"""TaskFlow. All UI actions use relative links to support MiniCloud's URL prefix."""

import csv, io, json, os, secrets, sqlite3
from datetime import datetime, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from flask import Flask, g, render_template, request, redirect, abort, Response
from werkzeug.exceptions import HTTPException

ROOT = Path(__file__).resolve().parent
STATES = ("To do", "In progress", "Done")
PRIORITIES = ("High", "Medium", "Low")
VIEWS = ("Board", "Today", "Upcoming", "Completed", "Trash")
ZONE = ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Kolkata"))


def today():
    return datetime.now(ZONE).date()


def read_fields(form):
    def field(key, size, default=""):
        value = form.get(key, "").strip() or default
        if len(value) > size or "\x00" in value:
            abort(400, "Check the length of " + key + ".")
        return value

    title = field("title", 120)
    if not title:
        abort(400, "Give the task a title.")
    priority = field("priority", 10, "Medium")
    cadence = field("cadence", 2, "0")
    if priority not in PRIORITIES or cadence not in ("0", "1", "7"):
        abort(400, "Invalid priority or repeat interval.")
    due = field("due", 10)
    if due:
        try:
            parsed = date.fromisoformat(due)
            if parsed.isoformat() != due or parsed.year > 9998:
                raise ValueError
        except ValueError:
            abort(400, "Choose a valid date before year 9999.")
    elif cadence != "0":
        abort(400, "A repeating task needs a due date.")
    checks = []
    for line in field("checks", 3000).splitlines():
        line = line.strip()
        if not line:
            continue
        done = line[:3].lower() == "[x]"
        label = (line[3:] if done else line).strip()
        if not 1 <= len(label) <= 120:
            abort(400, "Use 1–120 characters for each checklist item.")
        checks.append([label, done])
    if len(checks) > 20:
        abort(400, "Use up to 20 checklist items.")
    return (
        title,
        field("project", 30, "Personal"),
        field("notes", 1500),
        priority,
        due or None,
        int(cadence),
        json.dumps(checks),
    )


def insert(db, fields, previous=None):
    db.execute(
        """INSERT INTO task(title,project,notes,priority,due,cadence,checklist,previous,state,created)
    VALUES(?,?,?,?,?,?,?,?,'To do',?)""",
        (*fields, previous, today().isoformat()),
    )


def change(db, form):
    action = form.get("action")
    if action == "create":
        insert(db, read_fields(form))
        return
    row = db.execute("SELECT * FROM task WHERE id=?", (form.get("id"),)).fetchone()
    if not row:
        abort(404, "Task no longer available.")
    if str(row["revision"]) != form.get("revision"):
        abort(409, "This task changed in another tab. Reload before editing.")
    key = row["id"]
    if row["deleted"]:
        if action == "restore":
            db.execute("UPDATE task SET deleted=0 WHERE id=?", (key,))
        elif action == "purge" and form.get("confirm") == "yes":
            db.execute("DELETE FROM task WHERE id=?", (key,))
            return
        else:
            abort(400, "Confirm permanent deletion.")
    elif action == "trash":
        db.execute("UPDATE task SET deleted=1 WHERE id=?", (key,))
    elif action == "edit":
        if row["state"] == "Done":
            abort(400, "Reopen the task before editing.")
        db.execute(
            "UPDATE task SET title=?,project=?,notes=?,priority=?,due=?,cadence=?,checklist=? WHERE id=?",
            (*read_fields(form), key),
        )
    elif action == "check" and row["state"] != "Done":
        checks = json.loads(row["checklist"])
        index = form.get("index", "")
        if index not in map(str, range(len(checks))):
            abort(400, "Unknown checklist item.")
        item = checks[int(index)]
        item[1] = not item[1]
        db.execute("UPDATE task SET checklist=? WHERE id=?", (json.dumps(checks), key))
    elif action in STATES:
        if action == row["state"]:
            abort(400, "Already in this column.")
        finish = action == "Done"
        checks = json.loads(row["checklist"])
        if finish and any(not x[1] for x in checks):
            abort(400, "Finish the checklist first.")
        db.execute(
            "UPDATE task SET state=?,finished=? WHERE id=?",
            (action, today().isoformat() if finish else None, key),
        )
        # A unique parent key and the same transaction prevent duplicate successors.
        if (
            finish
            and row["cadence"]
            and not db.execute("SELECT 1 FROM task WHERE previous=?", (key,)).fetchone()
        ):
            due = date.fromisoformat(row["due"])
            interval = row["cadence"]
            steps = max(1, (today() - due).days // interval + 1)
            try:
                next_date = due + timedelta(days=steps * interval)
            except OverflowError:
                abort(400, "Choose an earlier due date.")
            if next_date.year > 9998:
                abort(400, "Choose an earlier due date.")
            insert(
                db,
                (
                    row["title"],
                    row["project"],
                    row["notes"],
                    row["priority"],
                    next_date.isoformat(),
                    interval,
                    json.dumps([[x[0], False] for x in checks]),
                ),
                key,
            )
    else:
        abort(400, "Invalid action.")
    db.execute("UPDATE task SET revision=revision+1 WHERE id=?", (key,))


def export(rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Title",
            "Project",
            "Status",
            "Priority",
            "Due",
            "Repeat days",
            "Notes",
            "Checklist",
            "Completed",
        ]
    )

    def safe(x):
        return (
            "'" + x
            if isinstance(x, str) and x.lstrip().startswith(("=", "+", "-", "@"))
            else x
        )

    for t in rows:
        writer.writerow(
            [
                safe(t[k])
                for k in (
                    "title",
                    "project",
                    "state",
                    "priority",
                    "due",
                    "cadence",
                    "notes",
                    "checklist",
                    "finished",
                )
            ]
        )
    return Response(
        "\ufeff" + buf.getvalue(),
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=TaskFlow.csv"},
    )


def create_app(path=None):
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=64000, TRUSTED_HOSTS=["localhost", "127.0.0.1", "[::1]"]
    )
    dbfile = Path(
        path
        or os.getenv("APP_DB")
        or (
            Path("/data")
            if Path("/data").is_dir() and os.access("/data", os.W_OK)
            else ROOT / "instance"
        )
        / "tasks.db"
    )
    app.config["DATABASE"] = str(dbfile)
    dbfile.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(dbfile)
    db.executescript((ROOT / "schema.sql").read_text())
    db.execute(
        "INSERT OR IGNORE INTO settings VALUES('csrf',?)", (secrets.token_hex(32),)
    )
    db.commit()
    db.close()

    @app.teardown_appcontext
    def close(error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.errorhandler(HTTPException)
    def error(e):
        return render_template("error.html", error=e), e.code

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    @app.route("/", methods=["GET", "POST"])
    def home():
        db = g.db = sqlite3.connect(dbfile, timeout=10)
        db.row_factory = sqlite3.Row
        token = db.execute("SELECT value FROM settings WHERE name='csrf'").fetchone()[0]
        if request.method == "POST":
            if not secrets.compare_digest(
                request.form.get("csrf", "").encode(), token.encode()
            ):
                abort(403, "Reload the workspace and try again.")
            with db:
                db.execute("BEGIN IMMEDIATE")
                change(db, request.form)
            from urllib.parse import urlencode

            keep = {
                k: request.args[k]
                for k in ("view", "q", "project", "priority")
                if request.args.get(k)
            }
            return redirect("./?" + urlencode(keep) if keep else "./", 303)
        now = today()
        day = now.isoformat()
        rows = [
            dict(r) for r in db.execute("""SELECT * FROM task ORDER BY due IS NULL,due,
        CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END,id DESC""")
        ]
        live = [r for r in rows if not r["deleted"]]
        if "export" in request.args:
            return export(live)
        view = request.args.get("view", "Board")
        if view not in VIEWS:
            abort(400, "Unknown view.")
        project = request.args.get("project", "")
        priority = request.args.get("priority", "")
        query = request.args.get("q", "").strip()
        edit = None
        if "edit" in request.args:
            edit = next(
                (
                    t
                    for t in live
                    if str(t["id"]) == request.args["edit"] and t["state"] != "Done"
                ),
                None,
            )
            if not edit:
                abort(404, "Open an active task to edit it.")
        tasks = []
        counts = dict.fromkeys(VIEWS, 0)
        for t in rows:
            t["items"] = json.loads(t["checklist"])
            t["checked"] = sum(x[1] for x in t["items"])
            t["late"] = bool(t["due"] and t["due"] < day and t["state"] != "Done")
            t["when"] = (
                (
                    "Today"
                    if t["due"] == day
                    else date.fromisoformat(t["due"]).strftime("%d %b %Y")
                )
                if t["due"]
                else "No date"
            )
            categories = ["Trash"] if t["deleted"] else ["Board"]
            if not t["deleted"]:
                if t["state"] == "Done":
                    categories.append("Completed")
                elif t["due"]:
                    categories.append("Today" if t["due"] <= day else "Upcoming")
            for c in categories:
                counts[c] += 1
            if (
                view not in categories
                or project
                and project != t["project"]
                or priority
                and priority != t["priority"]
            ):
                continue
            if (
                query.casefold()
                not in " ".join(
                    [t["title"], t["notes"], t["project"]] + [x[0] for x in t["items"]]
                ).casefold()
            ):
                continue
            tasks.append(t)
        return render_template(
            "index.html",
            token=token,
            tasks=tasks,
            edit=edit,
            adding="new" in request.args,
            view=view,
            counts=counts,
            query=query,
            project=project,
            priority=priority,
            priorities=PRIORITIES,
            states=STATES,
            projects=sorted({t["project"] for t in live}),
            day=day,
            now=now.strftime("%A, %d %B %Y"),
            overdue=sum(bool(t["late"]) for t in live),
            total=len(live),
        )

    return app


app = create_app()
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5051)
