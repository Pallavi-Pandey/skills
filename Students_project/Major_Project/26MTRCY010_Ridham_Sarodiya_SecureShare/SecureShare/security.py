"""Cryptographic primitives and audit verification for SecureShare."""
import base64
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import bcrypt
import jwt
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.x509.oid import NameOID

ZERO = "0" * 64
KEY_NAMES = ("master", "jwt", "audit", "privacy", "checkpoint")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def mac(key, obj):
    return hmac.new(key, canonical(obj), hashlib.sha256).hexdigest()


def atomic_write(path, content):
    """Atomically replace a private file; do not write secrets to logs."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        if os.name == "posix":
            os.chmod(path, 0o600)
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def create_keys(path):
    if path.exists():
        raise RuntimeError("Keys already exist; refusing to overwrite.")
    atomic_write(path, canonical({k: base64.b64encode(secrets.token_bytes(32)).decode() for k in KEY_NAMES}))


def load_keys(path):
    raw = json.loads(path.read_text())
    keys = {k: base64.b64decode(raw[k], validate=True) for k in KEY_NAMES}
    if any(len(v) != 32 for v in keys.values()):
        raise RuntimeError("Invalid key length")
    return keys


def password_ok(password):
    return (isinstance(password, str) and 10 <= len(password) and
            len(password.encode("utf-8")) <= 72)


def password_hash(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12))


def password_matches(password, hashed):
    if not isinstance(password, str) or len(password.encode("utf-8")) > 72:
        return False
    return bcrypt.checkpw(password.encode(), hashed)


def issue_token(keys, user, ttl=900):
    timestamp = datetime.now(timezone.utc)
    return jwt.encode({
        "sub": str(user["id"]), "iss": "SecureShare", "aud": "secureshare-api",
        "iat": timestamp, "exp": timestamp + timedelta(seconds=ttl),
        "jti": secrets.token_hex(16), "ver": user["token_version"]
    }, keys["jwt"], algorithm="HS256")


def decode_token(keys, token):
    return jwt.decode(token, keys["jwt"], algorithms=["HS256"],
                      issuer="SecureShare", audience="secureshare-api",
                      options={"require": ["sub", "exp", "iat", "jti", "ver", "iss", "aud"]})


def encrypt_file(keys, file_id, data):
    key = AESGCM.generate_key(bit_length=256)
    nonce, wrap_nonce = secrets.token_bytes(12), secrets.token_bytes(12)
    ciphertext = AESGCM(key).encrypt(nonce, data, ("file:" + file_id).encode())
    wrapped = AESGCM(keys["master"]).encrypt(wrap_nonce, key, ("key:" + file_id).encode())
    return nonce, ciphertext, wrap_nonce, wrapped


def decrypt_file(keys, row):
    key = AESGCM(keys["master"]).decrypt(row["wrap_nonce"], row["wrapped_key"], ("key:" + row["id"]).encode())
    return AESGCM(key).decrypt(row["nonce"], row["ciphertext"], ("file:" + row["id"]).encode())


def actor_alias(keys, username):
    return "user-" + mac(keys["privacy"], username.lower())[:16] if username else "anonymous"


def write_checkpoint(path, keys, count, tail):
    state = {"count": count, "tail": tail}
    atomic_write(path, canonical({"state": state, "signature": mac(keys["checkpoint"], state)}))


AUDIT_FIELDS = ("seq", "timestamp", "actor", "action", "status", "subject", "previous")


def verify_audit(db, keys, checkpoint):
    """Return (valid, message, count, tail). Never repair or reset evidence."""
    try:
        obj = json.loads(checkpoint.read_text())
        state = obj["state"]
        if not hmac.compare_digest(mac(keys["checkpoint"], state), obj["signature"]):
            return False, "Checkpoint signature mismatch", 0, ZERO
        previous, count = ZERO, 0
        for row in db.execute("SELECT * FROM audit ORDER BY seq"):
            count += 1
            if row["seq"] != count or row["previous"] != previous:
                return False, f"Sequence or previous hash mismatch at entry {count}", count, previous
            body = {k: row[k] for k in AUDIT_FIELDS}
            expected = mac(keys["audit"], body)
            if not hmac.compare_digest(expected, row["entry_hash"]):
                return False, f"HMAC mismatch at entry {count}", count, previous
            previous = expected
        if state != {"count": count, "tail": previous}:
            return False, "Checkpoint mismatch: entry removed, added, or database rolled back", count, previous
        return True, f"Verified {count} entries; chain and checkpoint match", count, previous
    except (OSError, ValueError, KeyError, TypeError) as e:
        return False, f"Audit/checkpoint unreadable ({type(e).__name__})", 0, ZERO


def append_audit(db, keys, count, previous, actor, action, status, subject=""):
    body = {"seq": count + 1, "timestamp": now(), "actor": actor,
            "action": action, "status": status, "subject": subject, "previous": previous}
    digest = mac(keys["audit"], body)
    db.execute("INSERT INTO audit VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
               (*[body[k] for k in AUDIT_FIELDS], digest))
    return count + 1, digest


def generate_certificate(directory):
    """Local training certificate with SANs for localhost and loopback."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    time = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(time - timedelta(minutes=5)).not_valid_after(time + timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost"),
                           x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    atomic_write(directory / "tls-key.pem", key.private_bytes(serialization.Encoding.PEM,
                 serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    atomic_write(directory / "tls-cert.pem", cert.public_bytes(serialization.Encoding.PEM))
