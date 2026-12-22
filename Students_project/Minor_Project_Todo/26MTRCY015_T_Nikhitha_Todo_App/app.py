from datetime import date
from flask import Flask, jsonify, render_template, request
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "activities.db"

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'Personal',
                activity_date TEXT NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/api/activities")
def list_activities():
    selected_date = request.args.get("date", date.today().isoformat())
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM activities WHERE activity_date = ? ORDER BY completed, id DESC",
            (selected_date,)
        ).fetchall()
    return jsonify([dict(row) for row in rows])

@app.post("/api/activities")
def add_activity():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    category = (data.get("category") or "Personal").strip()
    activity_date = (data.get("activity_date") or date.today().isoformat()).strip()
    notes = (data.get("notes") or "").strip()
    if not title:
        return jsonify({"error": "Please enter an activity title."}), 400
    try:
        date.fromisoformat(activity_date)
    except ValueError:
        return jsonify({"error": "Please choose a valid date."}), 400
    with get_db() as conn:
        cursor = conn.execute(
            "INSERT INTO activities (title, category, activity_date, notes) VALUES (?, ?, ?, ?)",
            (title, category, activity_date, notes)
        )
        conn.commit()
        row = conn.execute("SELECT * FROM activities WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return jsonify(dict(row)), 201

@app.patch("/api/activities/<int:activity_id>")
def update_activity(activity_id):
    data = request.get_json(silent=True) or {}
    with get_db() as conn:
        existing = conn.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
        if not existing:
            return jsonify({"error": "Activity not found."}), 404
        title = (data.get("title", existing["title"]) or "").strip()
        category = (data.get("category", existing["category"]) or "Personal").strip()
        notes = (data.get("notes", existing["notes"]) or "").strip()
        completed = int(bool(data.get("completed", existing["completed"])))
        activity_date = data.get("activity_date", existing["activity_date"])
        if not title:
            return jsonify({"error": "Activity title cannot be empty."}), 400
        conn.execute(
            """UPDATE activities SET title=?, category=?, notes=?, completed=?, activity_date=?
               WHERE id=?""",
            (title, category, notes, completed, activity_date, activity_id)
        )
        conn.commit()
        row = conn.execute("SELECT * FROM activities WHERE id = ?", (activity_id,)).fetchone()
    return jsonify(dict(row))

@app.delete("/api/activities/<int:activity_id>")
def delete_activity(activity_id):
    with get_db() as conn:
        cursor = conn.execute("DELETE FROM activities WHERE id = ?", (activity_id,))
        conn.commit()
    if cursor.rowcount == 0:
        return jsonify({"error": "Activity not found."}), 404
    return jsonify({"message": "Activity deleted."})

@app.get("/api/summary")
def summary():
    selected_date = request.args.get("date", date.today().isoformat())
    with get_db() as conn:
        total, done = conn.execute(
            """SELECT COUNT(*), COALESCE(SUM(completed), 0)
               FROM activities WHERE activity_date = ?""", (selected_date,)
        ).fetchone()
    return jsonify({"total": total, "completed": done, "pending": total - done})

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
