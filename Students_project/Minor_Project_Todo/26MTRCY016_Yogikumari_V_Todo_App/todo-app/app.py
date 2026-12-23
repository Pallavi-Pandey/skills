"""
To-Do List app: Flask (web server + REST API) + SQLite (database) + one HTML page (frontend).
The "Behind the scenes" panel shows every HTTP request and the SQL that ran, to explain how it works.
"""
import os
import sqlite3
import time
from collections import deque

from flask import Flask, g, jsonify, render_template, request

DB_PATH = os.environ.get("DB_PATH", "todo.db")
app = Flask(__name__)
TRACE = deque(maxlen=12)   # last requests, newest first (shown in the panel)


# ------------------------------------------------------------------ database layer
def db():
    """One SQLite connection per request, stored on Flask's request-scoped 'g' object."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.sql = []
    return g.db


def run(sql, params=()):
    """Run SQL with bound parameters (prevents SQL injection) and remember it for the trace."""
    g.sql.append(sql if not params else f"{sql}   -- params {tuple(params)}")
    cur = db().execute(sql, params)
    db().commit()
    return cur


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""CREATE TABLE IF NOT EXISTS todos(
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     title TEXT NOT NULL,
                     done INTEGER NOT NULL DEFAULT 0,
                     created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    con.commit()
    con.close()


@app.teardown_appcontext
def close_db(_):
    con = g.pop("db", None)
    if con is not None:
        con.close()


# ------------------------------------------------------------------ request tracing (middleware)
@app.before_request
def start_timer():
    g.t0 = time.perf_counter()


@app.after_request
def record(resp):
    if request.path.startswith("/api/") and request.path != "/api/trace":
        TRACE.appendleft({
            "time": time.strftime("%H:%M:%S"),
            "request": f"{request.method} {request.path}",
            "status": resp.status_code,
            "ms": round((time.perf_counter() - g.get("t0", time.perf_counter())) * 1000, 1),
            "sql": getattr(g, "sql", []),
        })
    return resp


# ------------------------------------------------------------------ REST API (CRUD)
@app.get("/api/todos")                       # READ
def list_todos():
    db()
    rows = run("SELECT id, title, done FROM todos ORDER BY id DESC").fetchall()
    return jsonify([dict(r) for r in rows])


@app.post("/api/todos")                      # CREATE
def add_todo():
    db()
    title = (request.get_json(silent=True) or {}).get("title", "").strip()
    if not title:
        return jsonify(error="title is required"), 400
    cur = run("INSERT INTO todos(title) VALUES (?)", (title[:200],))
    return jsonify(id=cur.lastrowid, title=title[:200], done=0), 201


@app.patch("/api/todos/<int:todo_id>")       # UPDATE (toggle done)
def toggle_todo(todo_id):
    db()
    cur = run("UPDATE todos SET done = 1 - done WHERE id = ?", (todo_id,))
    if cur.rowcount == 0:
        return jsonify(error="not found"), 404
    return jsonify(ok=True)


@app.delete("/api/todos/<int:todo_id>")      # DELETE
def delete_todo(todo_id):
    db()
    cur = run("DELETE FROM todos WHERE id = ?", (todo_id,))
    if cur.rowcount == 0:
        return jsonify(error="not found"), 404
    return "", 204


@app.get("/api/trace")
def trace():
    return jsonify(list(TRACE))


@app.get("/health")
def health():
    return "ok"


@app.get("/")
def index():
    return render_template("index.html")


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
