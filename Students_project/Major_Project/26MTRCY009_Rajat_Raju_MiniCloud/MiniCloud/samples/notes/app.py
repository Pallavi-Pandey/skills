import os, sqlite3
from flask import Flask, request, redirect, render_template_string

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def home():
    with sqlite3.connect(os.getenv("NOTES_DB", "/data/notes.db")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS note(id INTEGER PRIMARY KEY, body TEXT)")
        if request.method == "POST":
            ident = request.form.get("id")
            body = request.form.get("body", "").strip()[:2000]
            if "delete" in request.form:
                db.execute("DELETE FROM note WHERE id=?", (ident,))
            elif body and ident:
                db.execute("UPDATE note SET body=? WHERE id=?", (body, ident))
            elif body:
                db.execute("INSERT INTO note(body) VALUES(?)", (body,))
            return redirect("./", 303)
        return render_template_string(
            """<!doctype html><title>Paper | Notes</title><style>
body{max-width:760px;margin:7vh auto;background:#f5f4ec;color:#123c37;font:17px system-ui;padding:20px}
h1{font:54px Georgia;margin:12px 0}form{background:white;border-radius:16px;padding:20px;margin:18px 0}
textarea{font:18px system-ui;display:block;width:99%;border:none;min-height:76px}
button{padding:10px 18px;background:#14584a;color:white;border:0;border-radius:20px;cursor:pointer}
button[name=delete]{background:#f6e9de;color:#943e20}
</style><small>PAPER &nbsp; / &nbsp; SHARED NOTEBOOK</small><h1>Notes</h1>
<form method=post><textarea name=body placeholder="Write a note…" required></textarea><button>Add note</button></form>
{% for id,body in notes %}<form method=post><input type=hidden name=id value="{{id}}"><textarea name=body>{{body}}</textarea>
<button>Save changes</button> <button name=delete>Delete</button></form>{% endfor %}""",
            notes=db.execute("SELECT * FROM note ORDER BY id DESC").fetchall(),
        )
