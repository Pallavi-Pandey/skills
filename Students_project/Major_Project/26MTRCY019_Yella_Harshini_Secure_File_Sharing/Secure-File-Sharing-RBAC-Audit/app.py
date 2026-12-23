import os
import sqlite3
import hashlib
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

APP_DIR = Path(__file__).resolve().parent
DB_PATH = APP_DIR / "app.db"
UPLOAD_DIR = APP_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "replace-this-secret-key-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB
ALLOWED_EXTENSIONS = {"pdf", "txt", "png", "jpg", "jpeg", "csv", "docx", "xlsx", "zip"}

def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def audit(con, user_id, action, file_id=None, details=""):
    con.execute(
        "INSERT INTO audit_logs(user_id, action, file_id, details, created_at) VALUES(?,?,?,?,?)",
        (user_id, action, file_id, details[:250], datetime.now(timezone.utc).isoformat())
    )

def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','uploader','viewer')),
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS files(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            stored_name TEXT NOT NULL UNIQUE,
            original_name TEXT NOT NULL,
            owner_id INTEGER NOT NULL REFERENCES users(id),
            sha256 TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            uploaded_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS file_shares(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            granted_by INTEGER NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL,
            UNIQUE(file_id,user_id)
        );
        CREATE TABLE IF NOT EXISTS audit_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER REFERENCES users(id),
            action TEXT NOT NULL,
            file_id INTEGER REFERENCES files(id),
            details TEXT,
            created_at TEXT NOT NULL
        );
        """)
        admin_name = os.environ.get("BOOTSTRAP_ADMIN", "admin")
        admin_password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "AdminChange123!")
        exists = con.execute("SELECT id FROM users WHERE username=?", (admin_name,)).fetchone()
        if not exists:
            con.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                        (admin_name, generate_password_hash(admin_password), "admin", datetime.now(timezone.utc).isoformat()))

init_db()

def current_user():
    if "user_id" not in session:
        return None
    with connect() as con:
        return con.execute("SELECT id,username,role FROM users WHERE id=?", (session["user_id"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user["role"] not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def allowed_file(name):
    return "." in name and name.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def can_access(con, file_row, user):
    if user["role"] == "admin" or file_row["owner_id"] == user["id"]:
        return True
    return con.execute("SELECT 1 FROM file_shares WHERE file_id=? AND user_id=?",
                       (file_row["id"], user["id"])).fetchone() is not None

@app.route("/")
def index():
    return redirect(url_for("dashboard") if current_user() else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(username) > 40 or not username.isalnum():
            flash("Username must be 3–40 letters or digits.", "danger")
        elif len(password) < 10:
            flash("Password must be at least 10 characters.", "danger")
        else:
            try:
                with connect() as con:
                    con.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                                (username, generate_password_hash(password), "viewer", datetime.now(timezone.utc).isoformat()))
                flash("Account created. New accounts start as Viewer; an administrator can promote trusted users.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That username is already taken.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with connect() as con:
            user = con.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            with connect() as con:
                audit(con, user["id"], "LOGIN", details="Successful login")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    user = current_user()
    with connect() as con:
        audit(con, user["id"], "LOGOUT")
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    with connect() as con:
        rows = con.execute("""
          SELECT f.*, u.username AS owner_name,
          CASE WHEN f.owner_id=? THEN 'Owner' WHEN s.user_id IS NOT NULL THEN 'Shared' ELSE 'Admin' END AS access_type
          FROM files f JOIN users u ON u.id=f.owner_id
          LEFT JOIN file_shares s ON s.file_id=f.id AND s.user_id=?
          WHERE f.owner_id=? OR s.user_id=? OR ?
          ORDER BY f.uploaded_at DESC
        """, (user["id"], user["id"], user["id"], user["id"], 1 if user["role"]=="admin" else 0)).fetchall()
        users = con.execute("SELECT id,username FROM users WHERE id<>? ORDER BY username", (user["id"],)).fetchall()
    return render_template("dashboard.html", user=user, files=rows, users=users)

@app.route("/upload", methods=["POST"])
@login_required
@role_required("admin", "uploader")
def upload():
    user = current_user()
    file = request.files.get("file")
    if not file or not file.filename:
        flash("Choose a file first.", "danger")
        return redirect(url_for("dashboard"))
    clean = secure_filename(file.filename)
    if not clean or not allowed_file(clean):
        flash("File type not allowed. Allowed: " + ", ".join(sorted(ALLOWED_EXTENSIONS)), "danger")
        return redirect(url_for("dashboard"))
    data = file.read()
    if not data:
        flash("Empty files are not accepted.", "danger")
        return redirect(url_for("dashboard"))
    digest = hashlib.sha256(data).hexdigest()
    stored = hashlib.sha256((str(user["id"]) + datetime.now(timezone.utc).isoformat() + clean).encode()).hexdigest() + "_" + clean
    target = UPLOAD_DIR / stored
    target.write_bytes(data)
    with connect() as con:
        cur = con.execute("INSERT INTO files(stored_name,original_name,owner_id,sha256,size_bytes,uploaded_at) VALUES(?,?,?,?,?,?)",
                          (stored, clean, user["id"], digest, len(data), datetime.now(timezone.utc).isoformat()))
        audit(con, user["id"], "UPLOAD", cur.lastrowid, f"Uploaded {clean}; SHA256={digest}")
    flash("File uploaded securely.", "success")
    return redirect(url_for("dashboard"))

@app.route("/download/<int:file_id>")
@login_required
def download(file_id):
    user = current_user()
    with connect() as con:
        f = con.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not f or not can_access(con, f, user):
            audit(con, user["id"], "ACCESS_DENIED", file_id, "Download denied")
            abort(404)
        path = UPLOAD_DIR / f["stored_name"]
        if not path.is_file():
            abort(404)
        audit(con, user["id"], "DOWNLOAD", file_id, f"Downloaded {f['original_name']}")
        return send_file(path, as_attachment=True, download_name=f["original_name"])

@app.route("/share/<int:file_id>", methods=["POST"])
@login_required
def share(file_id):
    user = current_user()
    target_user_id = request.form.get("user_id", type=int)
    with connect() as con:
        f = con.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not f or (user["role"] != "admin" and f["owner_id"] != user["id"]):
            abort(403)
        target = con.execute("SELECT id,username FROM users WHERE id=?", (target_user_id,)).fetchone()
        if not target or target["id"] == f["owner_id"]:
            flash("Select a valid recipient.", "danger")
        else:
            try:
                con.execute("INSERT INTO file_shares(file_id,user_id,granted_by,created_at) VALUES(?,?,?,?)",
                            (file_id, target["id"], user["id"], datetime.now(timezone.utc).isoformat()))
                audit(con, user["id"], "SHARE", file_id, f"Shared with {target['username']}")
                flash(f"Shared with {target['username']}.", "success")
            except sqlite3.IntegrityError:
                flash("This user already has access.", "warning")
    return redirect(url_for("dashboard"))

@app.route("/revoke/<int:file_id>/<int:user_id>", methods=["POST"])
@login_required
def revoke(file_id, user_id):
    user = current_user()
    with connect() as con:
        f = con.execute("SELECT * FROM files WHERE id=?", (file_id,)).fetchone()
        if not f or (user["role"] != "admin" and f["owner_id"] != user["id"]):
            abort(403)
        con.execute("DELETE FROM file_shares WHERE file_id=? AND user_id=?", (file_id, user_id))
        audit(con, user["id"], "REVOKE_SHARE", file_id, f"Revoked user_id={user_id}")
    flash("Access revoked.", "success")
    return redirect(url_for("dashboard"))

@app.route("/admin/users", methods=["GET", "POST"])
@login_required
@role_required("admin")
def admin_users():
    admin = current_user()
    if request.method == "POST":
        uid = request.form.get("user_id", type=int)
        role = request.form.get("role")
        if role not in ("viewer", "uploader", "admin"):
            abort(400)
        with connect() as con:
            target = con.execute("SELECT id,username FROM users WHERE id=?", (uid,)).fetchone()
            if target and target["id"] != admin["id"]:
                con.execute("UPDATE users SET role=? WHERE id=?", (role, uid))
                audit(con, admin["id"], "ROLE_CHANGE", details=f"{target['username']} => {role}")
                flash("Role updated.", "success")
            else:
                flash("You cannot change your own role here.", "warning")
        return redirect(url_for("admin_users"))
    with connect() as con:
        users = con.execute("SELECT id,username,role,created_at FROM users ORDER BY id").fetchall()
    return render_template("admin_users.html", user=admin, users=users)

@app.route("/admin/audit")
@login_required
@role_required("admin")
def audit_view():
    user = current_user()
    with connect() as con:
        logs = con.execute("""SELECT a.*, u.username, f.original_name
            FROM audit_logs a LEFT JOIN users u ON u.id=a.user_id
            LEFT JOIN files f ON f.id=a.file_id ORDER BY a.id DESC LIMIT 300""").fetchall()
    return render_template("audit.html", user=user, logs=logs)

@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="You do not have permission to perform this action."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="The requested resource was not found."), 404

@app.errorhandler(413)
def too_large(_):
    flash("Upload limit is 16 MB.", "danger")
    return redirect(url_for("dashboard"))

if __name__ == "__main__":
    app.run(debug=True)
