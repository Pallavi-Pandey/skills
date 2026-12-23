import sqlite3
from pathlib import Path
from flask import Flask, render_template, request, redirect

app = Flask(__name__)
database = Path(__file__).with_name("tasks.db")


@app.route("/", methods=["GET", "POST"])
def home():
    error = ""
    with sqlite3.connect(database) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            done INTEGER DEFAULT 0
        )""")

        if request.method == "POST":
            action = request.form["action"]
            if action == "add":
                title = request.form["title"].strip()
                if 1 <= len(title) <= 100:
                    db.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
                else:
                    error = "Enter a task with 1 to 100 characters."
            elif action == "toggle":
                db.execute("UPDATE tasks SET done = 1 - done WHERE id = ?",
                           (request.form["id"],))
            elif action == "delete":
                db.execute("DELETE FROM tasks WHERE id = ?", (request.form["id"],))

            if not error:
                return redirect("/", code=303)

        tasks = db.execute("SELECT id, title, done FROM tasks ORDER BY id DESC").fetchall()

    return render_template("index.html", tasks=tasks, error=error)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5052)
