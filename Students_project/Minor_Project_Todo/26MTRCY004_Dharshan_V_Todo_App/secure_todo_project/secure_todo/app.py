import os
from datetime import timedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, g
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix
from database import init_db, get_db

def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-this-secret"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        MAX_CONTENT_LENGTH=16 * 1024,
        WTF_CSRF_TIME_LIMIT=3600,
    )
    if test_config:
        app.config.update(test_config)

    csrf = CSRFProtect(app)
    limiter = Limiter(get_remote_address, app=app, default_limits=["200 per hour", "50 per minute"],
                      storage_uri="memory://")

    @app.after_request
    def security_headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self'; script-src 'self'; "
            "img-src 'self' data:; object-src 'none'; base-uri 'self'; "
            "frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.before_request
    def load_user():
        g.user_id = session.get("user_id")

    @app.route("/")
    def index():
        if not g.user_id:
            return redirect(url_for("login"))
        db = get_db()
        todos = db.execute(
            "SELECT id, title, description, completed, created_at FROM todos "
            "WHERE user_id = ? ORDER BY id DESC", (g.user_id,)
        ).fetchall()
        return render_template("index.html", todos=todos)

    @app.route("/register", methods=["GET", "POST"])
    @limiter.limit("5 per minute")
    def register():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            if not (3 <= len(username) <= 32) or not username.replace("_", "").isalnum():
                flash("Username must be 3–32 characters (letters, numbers, underscore).", "error")
                return render_template("register.html")
            if len(password) < 12 or len(password) > 128:
                flash("Password must be 12–128 characters.", "error")
                return render_template("register.html")
            db = get_db()
            try:
                cur = db.execute("INSERT INTO users(username, password_hash) VALUES (?, ?)",
                                 (username, generate_password_hash(password)))
                db.commit()
                session.clear()
                session.permanent = True
                session["user_id"] = cur.lastrowid
                return redirect(url_for("index"))
            except Exception:
                db.rollback()
                flash("That username may already be registered.", "error")
        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    @limiter.limit("5 per minute")
    def login():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            user = get_db().execute("SELECT id, password_hash FROM users WHERE username = ?", (username,)).fetchone()
            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session.permanent = True
                session["user_id"] = user["id"]
                return redirect(url_for("index"))
            flash("Invalid username or password.", "error")
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    def require_login():
        if not g.user_id:
            abort(401)

    @app.post("/todos")
    def add_todo():
        require_login()
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        if not title or len(title) > 120 or len(description) > 1000:
            flash("Title is required (max 120 chars); description max is 1000 chars.", "error")
            return redirect(url_for("index"))
        db = get_db()
        db.execute("INSERT INTO todos(user_id, title, description) VALUES (?, ?, ?)",
                   (g.user_id, title, description))
        db.commit()
        return redirect(url_for("index"))

    @app.post("/todos/<int:todo_id>/toggle")
    def toggle_todo(todo_id):
        require_login()
        db = get_db()
        db.execute("UPDATE todos SET completed = CASE completed WHEN 0 THEN 1 ELSE 0 END "
                   "WHERE id = ? AND user_id = ?", (todo_id, g.user_id))
        db.commit()
        return redirect(url_for("index"))

    @app.post("/todos/<int:todo_id>/delete")
    def delete_todo(todo_id):
        require_login()
        db = get_db()
        db.execute("DELETE FROM todos WHERE id = ? AND user_id = ?", (todo_id, g.user_id))
        db.commit()
        return redirect(url_for("index"))

    @app.errorhandler(413)
    def too_large(_):
        return "Request too large.", 413

    with app.app_context():
        init_db()

    return app

app = create_app()

if __name__ == "__main__":
    # Development server only. Use a production WSGI server for deployment.
    app.run(host="127.0.0.1", port=5000, debug=False)
