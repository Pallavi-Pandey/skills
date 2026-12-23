"""SQLite persistence: encrypted file content only; no upload directory."""
import sqlite3
from pathlib import Path
from security import create_keys, load_keys, password_hash, password_ok, now, generate_certificate, write_checkpoint, ZERO, actor_alias, append_audit

SCHEMA = """
CREATE TABLE users (
 id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash BLOB NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('admin','editor','viewer')),
 failed_logins INTEGER NOT NULL DEFAULT 0, locked_until INTEGER NOT NULL DEFAULT 0,
 token_version INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);
CREATE TABLE files (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, owner INTEGER NOT NULL REFERENCES users(id),
 size INTEGER NOT NULL, created_at TEXT NOT NULL, nonce BLOB NOT NULL,
 ciphertext BLOB NOT NULL, wrap_nonce BLOB NOT NULL, wrapped_key BLOB NOT NULL
);
CREATE TABLE acl (
 file_id TEXT NOT NULL REFERENCES files(id) ON DELETE CASCADE,
 user_id INTEGER NOT NULL REFERENCES users(id), PRIMARY KEY(file_id,user_id)
);
CREATE TABLE audit (
 seq INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, actor TEXT NOT NULL,
 action TEXT NOT NULL, status INTEGER NOT NULL, subject TEXT NOT NULL,
 previous TEXT NOT NULL, entry_hash TEXT NOT NULL
);
CREATE TABLE downloads (
 id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
 file_id TEXT NOT NULL, timestamp INTEGER NOT NULL
);
CREATE INDEX downloads_user_time ON downloads(user_id, timestamp);
CREATE TABLE alerts (
 id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, actor TEXT NOT NULL,
 kind TEXT NOT NULL, detail TEXT NOT NULL
);
"""

def connect(directory):
    db = sqlite3.connect(Path(directory) / "secureshare.db", timeout=15, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=15000")
    return db


def initialize(directory, username, password):
    directory = Path(directory)
    if not password_ok(password):
        raise ValueError("Password must be at least 10 characters and at most 72 UTF-8 bytes.")
    if directory.exists() and any(directory.iterdir()):
        raise RuntimeError("Data directory is not empty. Refusing to overwrite existing data.")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    create_keys(directory / "keys.json")
    keys = load_keys(directory / "keys.json")
    db = connect(directory)
    try:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO users(username,password_hash,role,created_at) VALUES (?,?,?,?)",
                   (username, password_hash(password), "admin", now()))
        count, tail = append_audit(db, keys, 0, ZERO, actor_alias(keys, username), "bootstrap_admin", 201)
        write_checkpoint(directory / "audit-checkpoint.json", keys, count, tail)
    finally:
        db.close()
    generate_certificate(directory)
