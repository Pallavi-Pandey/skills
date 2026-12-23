"""Secure To-Do List web app: Flask + SQLite."""
import hmac
import os
import secrets
import sqlite3
import time
from datetime import date
from functools import wraps

from flask import Flask, abort, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

PRIORITIES = ("High", "Medium", "Low")
FILTERS = ("all", "pending", "done")
MAX_ATTEMPTS, WINDOW = 5, 60  # failed logins allowed per address per minute


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path or os.path.join(app.root_path, "secure_todo.db")
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    failures = {}  # address -> times of recent failed logins

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            sent = request.form.get("csrf", "")
            if not hmac.compare_digest(sent.encode(), session.get("csrf", "").encode()) or not sent:
                abort(400)

    @app.after_request
    def security_headers(response):
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        conn = g.pop("db", None)
        if conn:
            conn.close()

    with app.app_context():
        db().execute(
            """CREATE TABLE IF NOT EXISTS users (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                   password_hash TEXT NOT NULL
               )"""
        )
        db().execute(
            """CREATE TABLE IF NOT EXISTS tasks (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   user_id INTEGER NOT NULL REFERENCES users(id),
                   title TEXT NOT NULL,
                   priority TEXT NOT NULL,
                   due TEXT,
                   done INTEGER NOT NULL DEFAULT 0
               )"""
        )
        db().commit()

    def read_form():
        """Validate the task form. Returns (title, priority, due)."""
        title = request.form.get("title", "").strip()
        priority = request.form.get("priority", "Medium")
        due = request.form.get("due", "").strip() or None
        if not title or len(title) > 200 or priority not in PRIORITIES:
            abort(400)
        if due:
            try:
                date.fromisoformat(due)
            except ValueError:
                abort(400)
        return title, priority, due

    def find(task_id):
        row = db().execute("SELECT * FROM tasks WHERE id = ? AND user_id = ?",
                           (task_id, session["user_id"])).fetchone()
        if row is None:
            abort(404)
        return row

    def run(sql, args=()):
        db().execute(sql, args)
        db().commit()

    @app.route("/register", methods=["GET", "POST"])
    def register():
        error = None
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            if not 3 <= len(username) <= 30 or not username.isalnum():
                error = "Username must be 3 to 30 letters or digits."
            elif not 8 <= len(password) <= 128:
                error = "Password must be 8 to 128 characters."
            else:
                try:
                    run("INSERT INTO users (username, password_hash) VALUES (?, ?)",
                        (username, generate_password_hash(password)))
                    return redirect(url_for("login"))
                except sqlite3.IntegrityError:
                    error = "That username is taken."
        return render_template("auth.html", title="Register", error=error)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            address, now = request.remote_addr, time.monotonic()
            recent = [t for t in failures.get(address, []) if now - t < WINDOW]
            if len(recent) >= MAX_ATTEMPTS:
                return render_template("auth.html", title="Login",
                                       error="Too many attempts. Wait a minute."), 429
            user = db().execute("SELECT * FROM users WHERE username = ?",
                                (request.form.get("username", "").strip(),)).fetchone()
            if user and check_password_hash(user["password_hash"],
                                            request.form.get("password", "")):
                failures.pop(address, None)
                session.clear()
                session["user_id"], session["username"] = user["id"], user["username"]
                return redirect(url_for("index"))
            failures[address] = recent + [now]
            error = "Wrong username or password."
        return render_template("auth.html", title="Login", error=error)

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @login_required
    def index():
        show = request.args.get("show", "all")
        if show not in FILTERS:
            show = "all"
        where = {"all": "", "pending": "AND done = 0", "done": "AND done = 1"}[show]
        tasks = db().execute(
            f"""SELECT * FROM tasks WHERE user_id = ? {where}
                ORDER BY done,
                         CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END,
                         due IS NULL, due, id""",
            (session["user_id"],),
        ).fetchall()
        pending = db().execute("SELECT COUNT(*) FROM tasks WHERE user_id = ? AND done = 0",
                               (session["user_id"],)).fetchone()[0]
        return render_template(
            "index.html", tasks=tasks, show=show, pending=pending,
            filters=FILTERS, priorities=PRIORITIES, today=date.today().isoformat(),
        )

    @app.post("/add")
    @login_required
    def add():
        run("INSERT INTO tasks (user_id, title, priority, due) VALUES (?, ?, ?, ?)",
            (session["user_id"], *read_form()))
        return redirect(url_for("index"))

    @app.post("/toggle/<int:task_id>")
    @login_required
    def toggle(task_id):
        find(task_id)
        run("UPDATE tasks SET done = 1 - done WHERE id = ?", (task_id,))
        return redirect(url_for("index"))

    @app.route("/edit/<int:task_id>", methods=["GET", "POST"])
    @login_required
    def edit(task_id):
        task = find(task_id)
        if request.method == "POST":
            run("UPDATE tasks SET title = ?, priority = ?, due = ? WHERE id = ?",
                (*read_form(), task_id))
            return redirect(url_for("index"))
        return render_template("edit.html", task=task, priorities=PRIORITIES)

    @app.post("/delete/<int:task_id>")
    @login_required
    def delete(task_id):
        find(task_id)
        run("DELETE FROM tasks WHERE id = ?", (task_id,))
        return redirect(url_for("index"))

    return app


if __name__ == "__main__":
    create_app().run()
