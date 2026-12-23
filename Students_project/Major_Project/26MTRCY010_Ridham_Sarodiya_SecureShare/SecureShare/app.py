"""SecureShare: local academic secure file sharing service."""
import argparse
import getpass
import io
import json
import os
import re
import secrets
import ssl
import sys
import time
import uuid
from pathlib import Path

import jwt
from cryptography.exceptions import InvalidTag
from flask import Flask, g, jsonify, render_template, request, send_file
from werkzeug.exceptions import HTTPException

from database import connect, initialize
from security import (actor_alias, append_audit, decode_token, decrypt_file, encrypt_file,
                      issue_token, load_keys, now, password_hash, password_matches,
                      password_ok, verify_audit, write_checkpoint)

BASE = Path(__file__).resolve().parent
DEFAULT_DATA = BASE / "data"
USERNAME = re.compile(r"^[a-zA-Z0-9_]{3,32}$")
FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()\-]{0,119}$")
FILE_ID = re.compile(r"^[0-9a-f]{32}$")
MAX_FILE = 5 * 1024 * 1024
LOCK_SECONDS = 300
DOWNLOAD_LIMIT = 5
DOWNLOAD_WINDOW = 60
ROLES = {"admin", "editor", "viewer"}
PUBLIC = {"register", "login"}


def problem(message, status):
    return jsonify(error=message), status


def fields():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def username_valid(value):
    return isinstance(value, str) and USERNAME.fullmatch(value) is not None


def name_valid(value):
    return (isinstance(value, str) and FILENAME.fullmatch(value) is not None
            and ".." not in value and not value.endswith((" ", ".")))


def metadata(row):
    return {k: row[k] for k in ("id", "name", "size", "created_at", "owner_name")}


def create_app(data_dir=DEFAULT_DATA, testing=False):
    data_dir = Path(data_dir).resolve()
    keys = load_keys(data_dir / "keys.json")
    checkpoint = data_dir / "audit-checkpoint.json"
    dummy_hash = password_hash(secrets.token_urlsafe(24))
    app = Flask(__name__)
    app.config.update(TESTING=testing, MAX_CONTENT_LENGTH=MAX_FILE,
                      JSON_SORT_KEYS=False)
    app.config["DATA_DIR"] = str(data_dir)

    def alert(kind, detail):
        g.db.execute("INSERT INTO alerts(timestamp,actor,kind,detail) VALUES (?,?,?,?)",
                     (now(), g.actor, kind, detail))

    def get_user(uid):
        return g.db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

    def can_read(row):
        user = g.user
        return (user["role"] == "admin" or row["owner"] == user["id"] or
                g.db.execute("SELECT 1 FROM acl WHERE file_id=? AND user_id=?",
                             (row["id"], user["id"])).fetchone() is not None)

    def can_manage(row):
        return g.user["role"] == "admin" or (g.user["role"] == "editor" and row["owner"] == g.user["id"])

    def get_file(file_id):
        if not FILE_ID.fullmatch(file_id):
            return None
        g.subject = file_id
        # Do not load file ciphertext for listing; load it only for a single operation.
        return g.db.execute("SELECT f.*,u.username AS owner_name FROM files f JOIN users u ON u.id=f.owner WHERE f.id=?",
                            (file_id,)).fetchone()

    @app.before_request
    def authenticate_and_begin():
        if not request.path.startswith("/api/"):
            return None
        if not request.is_secure and not testing:
            return problem("HTTPS is required", 400)
        g.db = connect(data_dir)
        g.db.execute("BEGIN IMMEDIATE")
        g.actor = "anonymous"
        g.subject = ""
        g.action = request.endpoint or "unknown_api"
        g.audit_ready = False
        valid, message, g.count, g.tail = verify_audit(g.db, keys, checkpoint)
        if not valid:
            return problem("Audit integrity check failed; service closed for investigation.", 503)
        g.audit_ready = True
        if request.endpoint in PUBLIC and request.method == "POST":
            return None
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer ") or len(header) > 4096:
            g.action = "missing_token"
            return problem("Authentication required", 401)
        try:
            claims = decode_token(keys, header[7:])
            user = get_user(int(claims["sub"]))
            if user is None or claims["ver"] != user["token_version"]:
                raise jwt.InvalidTokenError("revoked")
            g.actor = actor_alias(keys, user["username"])
            if user["locked_until"] > int(time.time()):
                g.action = "locked_token"
                return problem("Account temporarily locked", 423)
            g.user = user
        except jwt.ExpiredSignatureError:
            g.action = "expired_token"
            return problem("Session expired. Log in again.", 401)
        except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
            g.action = "invalid_token"
            return problem("Invalid or revoked session", 401)
        return None

    @app.after_request
    def finish(response):
        # Every API attempt that reaches the verified audit store is recorded,
        # including unauthorized requests. No token, password, file content or raw username.
        if getattr(g, "audit_ready", False):
            try:
                if response.status_code >= 500:
                    g.db.rollback()
                    g.db.execute("BEGIN IMMEDIATE")
                    valid, _, g.count, g.tail = verify_audit(g.db, keys, checkpoint)
                    if not valid:
                        raise RuntimeError("Audit changed")
                count, tail = append_audit(g.db, keys, g.count, g.tail, g.actor,
                                           g.action, response.status_code, g.subject)
                # Hold SQLite's write reservation until the checkpoint is written.
                # The signed file is deliberately separate from the database; crash between
                # updates is fail-closed, not silently recovered.
                write_checkpoint(checkpoint, keys, count, tail)
                g.db.commit()
            except Exception:
                g.db.rollback()
                app.logger.exception("Unable to commit audited request")
                response = jsonify(error="Audit persistence failed; operation blocked or requires investigation.")
                response.status_code = 503
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=86400"
        return response

    @app.teardown_request
    def close_db(_error):
        db = g.pop("db", None)
        if db is not None:
            db.rollback()
            db.close()

    @app.errorhandler(HTTPException)
    def http_error(e):
        if request.path.startswith("/api/"):
            return problem(e.description if e.code < 500 else "Server error", e.code)
        return e

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.post("/api/register")
    def register():
        body = fields()
        username, password = body.get("username"), body.get("password")
        if not username_valid(username) or not password_ok(password):
            return problem("Use a 3–32 character username (letters, digits, underscore) and a 10+ character password (72 UTF-8 bytes maximum).", 400)
        username = username.lower()
        g.actor = actor_alias(keys, username)
        if g.db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            return problem("Username already registered", 409)
        g.db.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES (?,?,?,?)",
                     (username, password_hash(password), "viewer", now()))
        return jsonify(message="Account registered. Log in as a viewer.", role="viewer"), 201

    @app.post("/api/login")
    def login():
        body = fields()
        username, password = body.get("username"), body.get("password")
        if not username_valid(username) or not isinstance(password, str):
            return problem("Invalid credentials", 401)
        username = username.lower()
        g.actor = actor_alias(keys, username)
        user = g.db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        timestamp = int(time.time())
        if user and user["locked_until"] > timestamp:
            g.action = "login_locked"
            return problem("Account temporarily locked. Try again in 5 minutes.", 423)
        valid = password_matches(password, user["password_hash"] if user else dummy_hash)
        if not user or not valid:
            g.action = "login_failed"
            if user:
                failed = (0 if user["locked_until"] else user["failed_logins"]) + 1
                if failed >= 5:
                    g.db.execute("UPDATE users SET failed_logins=?,locked_until=?,token_version=token_version+1 WHERE id=?",
                                 (failed, timestamp + LOCK_SECONDS, user["id"]))
                    g.action = "account_locked"
                    alert("BRUTE_FORCE", "Five consecutive failed logins; account locked for five minutes.")
                    return problem("Account temporarily locked. Try again in 5 minutes.", 423)
                g.db.execute("UPDATE users SET failed_logins=?,locked_until=0 WHERE id=?", (failed, user["id"]))
            return problem("Invalid credentials", 401)
        g.db.execute("UPDATE users SET failed_logins=0,locked_until=0 WHERE id=?", (user["id"],))
        return jsonify(access_token=issue_token(keys, user), token_type="Bearer", expires_in=900,
                       user={"username": user["username"], "role": user["role"]})

    @app.get("/api/me")
    def me():
        return jsonify(username=g.user["username"], role=g.user["role"], alias=g.actor)

    @app.post("/api/logout")
    def logout():
        g.db.execute("UPDATE users SET token_version=token_version+1 WHERE id=?", (g.user["id"],))
        return jsonify(message="All current sessions revoked")

    @app.get("/api/files")
    def files():
        if g.user["role"] == "admin":
            rows = g.db.execute("SELECT f.id,f.name,f.owner,f.size,f.created_at,u.username owner_name FROM files f JOIN users u ON u.id=f.owner ORDER BY f.created_at DESC")
        else:
            rows = g.db.execute("""SELECT f.id,f.name,f.owner,f.size,f.created_at,u.username owner_name
                FROM files f JOIN users u ON u.id=f.owner WHERE f.owner=? OR EXISTS
                (SELECT 1 FROM acl WHERE file_id=f.id AND user_id=?) ORDER BY f.created_at DESC""",
                (g.user["id"], g.user["id"]))
        return jsonify(files=[dict(metadata(row), can_manage=can_manage(row)) for row in rows])

    @app.post("/api/files")
    def upload():
        if g.user["role"] not in {"admin", "editor"}:
            return problem("Only administrators and editors may upload files", 403)
        name = request.args.get("name", "")
        if not name_valid(name):
            g.action = "unsafe_filename_rejected"
            return problem("Unsafe filename. Use letters, numbers, spaces, dots, underscores or hyphens; no paths.", 400)
        if request.mimetype != "application/octet-stream":
            return problem("Send raw application/octet-stream data", 415)
        content = request.get_data(cache=False)
        if not content:
            return problem("File must not be empty", 400)
        file_id = uuid.uuid4().hex
        g.subject = file_id
        nonce, ciphertext, wrap_nonce, wrapped = encrypt_file(keys, file_id, content)
        g.db.execute("INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?)",
                     (file_id, name, g.user["id"], len(content), now(), nonce, ciphertext, wrap_nonce, wrapped))
        return jsonify(id=file_id, name=name, size=len(content), message="File encrypted and stored"), 201

    @app.get("/api/files/<file_id>/download")
    def download(file_id):
        row = get_file(file_id)
        if row is None or not can_read(row):
            return problem("File not found or access denied", 404)
        try:
            content = decrypt_file(keys, row)
        except InvalidTag:
            g.action = "ciphertext_tamper_detected"
            alert("FILE_INTEGRITY", "AES-GCM authentication failed for a file.")
            return problem("File integrity verification failed", 409)
        timestamp = int(time.time())
        g.db.execute("INSERT INTO downloads(user_id,file_id,timestamp) VALUES (?,?,?)",
                     (g.user["id"], file_id, timestamp))
        recent = g.db.execute("SELECT COUNT(*) FROM downloads WHERE user_id=? AND timestamp>=?",
                              (g.user["id"], timestamp - DOWNLOAD_WINDOW)).fetchone()[0]
        if recent == DOWNLOAD_LIMIT:
            alert("UNUSUAL_DOWNLOAD", "Five downloads within a rolling one-minute window.")
        return send_file(io.BytesIO(content), mimetype="application/octet-stream", as_attachment=True,
                         download_name=row["name"], max_age=0)

    @app.get("/api/files/<file_id>/sharing")
    def sharing(file_id):
        row = get_file(file_id)
        if row is None or not can_manage(row):
            return problem("File not found or access denied", 404)
        users = g.db.execute("SELECT u.username FROM acl a JOIN users u ON u.id=a.user_id WHERE file_id=? ORDER BY u.username", (file_id,))
        return jsonify(users=[u["username"] for u in users])

    @app.post("/api/files/<file_id>/sharing")
    def share(file_id):
        row = get_file(file_id)
        if row is None or not can_manage(row):
            return problem("File not found or access denied", 404)
        username = fields().get("username")
        if not username_valid(username):
            return problem("Invalid username", 400)
        target = g.db.execute("SELECT id FROM users WHERE username=?", (username.lower(),)).fetchone()
        if not target:
            return problem("User not found", 404)
        if target["id"] == row["owner"]:
            return problem("Owner already has access", 400)
        g.db.execute("INSERT OR IGNORE INTO acl VALUES (?,?)", (file_id, target["id"]))
        return jsonify(message="Download access granted")

    @app.delete("/api/files/<file_id>/sharing")
    def revoke(file_id):
        row = get_file(file_id)
        if row is None or not can_manage(row):
            return problem("File not found or access denied", 404)
        username = fields().get("username")
        if not username_valid(username):
            return problem("Invalid username", 400)
        g.db.execute("DELETE FROM acl WHERE file_id=? AND user_id=(SELECT id FROM users WHERE username=?)",
                     (file_id, username.lower()))
        return jsonify(message="Sharing permission removed")

    @app.delete("/api/files/<file_id>")
    def delete_file(file_id):
        row = get_file(file_id)
        if row is None or not can_manage(row):
            return problem("File not found or access denied", 404)
        g.db.execute("DELETE FROM files WHERE id=?", (file_id,))
        return jsonify(message="File deleted")

    @app.get("/api/users")
    def users():
        if g.user["role"] != "admin":
            return problem("Administrator access required", 403)
        return jsonify(users=[dict(row) for row in g.db.execute("SELECT id,username,role,failed_logins,locked_until FROM users ORDER BY id")])

    @app.patch("/api/users/<int:uid>/role")
    def set_role(uid):
        if g.user["role"] != "admin":
            return problem("Administrator access required", 403)
        role = fields().get("role")
        if not isinstance(role, str) or role not in ROLES or uid == g.user["id"]:
            return problem("Invalid role or cannot change your own role", 400)
        target = get_user(uid)
        if not target:
            return problem("User not found", 404)
        g.subject = actor_alias(keys, target["username"])
        g.db.execute("UPDATE users SET role=?,token_version=token_version+1 WHERE id=?", (role, uid))
        return jsonify(message="Role updated; target user must log in again")

    @app.post("/api/users/<int:uid>/unlock")
    def unlock(uid):
        if g.user["role"] != "admin":
            return problem("Administrator access required", 403)
        target = get_user(uid)
        if not target:
            return problem("User not found", 404)
        g.subject = actor_alias(keys, target["username"])
        g.db.execute("UPDATE users SET failed_logins=0,locked_until=0 WHERE id=?", (uid,))
        return jsonify(message="Account unlocked")

    @app.get("/api/audit")
    def audit():
        if g.user["role"] == "admin":
            rows = g.db.execute("SELECT seq,timestamp,actor,action,status,subject,entry_hash FROM audit ORDER BY seq DESC LIMIT 200")
        else:
            rows = g.db.execute("SELECT seq,timestamp,actor,action,status FROM audit WHERE actor=? ORDER BY seq DESC LIMIT 200", (g.actor,))
        return jsonify(entries=[dict(row) for row in rows], scope="organisation" if g.user["role"] == "admin" else "personal")

    @app.get("/api/audit/verify")
    def audit_status():
        if g.user["role"] != "admin":
            return problem("Administrator access required", 403)
        return jsonify(valid=True, checked_entries=g.count, message="Audit chain and independent checkpoint match")

    @app.get("/api/alerts")
    def alerts():
        if g.user["role"] != "admin":
            return problem("Administrator access required", 403)
        return jsonify(alerts=[dict(row) for row in g.db.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 200")])

    return app


def main():
    parser = argparse.ArgumentParser(description="SecureShare local project")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA, help="Separate private runtime directory")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--admin", default="admin")
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=5443)
    commands.add_parser("verify-audit")
    args = parser.parse_args()
    directory = args.data_dir.resolve()
    if args.command == "init":
        if not username_valid(args.admin):
            parser.error("Invalid administrator username")
        password = getpass.getpass("Create admin password (10+ characters): ")
        if password != getpass.getpass("Confirm password: "):
            parser.error("Passwords do not match")
        initialize(directory, args.admin.lower(), password)
        print("Initialized. Start with python app.py serve")
    elif args.command == "verify-audit":
        keys = load_keys(directory / "keys.json")
        db = connect(directory)
        try:
            db.execute("BEGIN IMMEDIATE")
            valid, message, _, _ = verify_audit(db, keys, directory / "audit-checkpoint.json")
            print(("PASS: " if valid else "FAIL: ") + message)
            return 0 if valid else 1
        finally:
            db.close()
    elif args.command == "serve":
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(directory / "tls-cert.pem", directory / "tls-key.pem")
        create_app(directory).run(host="127.0.0.1", port=args.port, ssl_context=context,
                                  debug=False, use_reloader=False, threaded=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
