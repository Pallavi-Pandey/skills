"""Test/attack harness: an isolated app instance with a temp database, seeded users and helper calls."""
import base64
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PASSWORD = "Correct-Horse-Battery-9"
USERS = {  # username -> role
    "alice": "developer", "bob": "approver", "carol": "app_user", "erin": "app_user", "dave": "auditor",
}


def bootstrap_env() -> Path:
    """Point the app at a throwaway DB/storage dir. Must run BEFORE importing backend.*"""
    from cryptography.fernet import Fernet

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    tmp = Path(tempfile.mkdtemp(prefix="patchgate-test-"))
    os.environ["PATCHGATE_DATABASE_URL"] = f"sqlite:///{tmp / 'test.db'}"
    os.environ["PATCHGATE_STORAGE_DIR"] = str(tmp / "builds")
    os.environ["PATCHGATE_SECRET_KEY"] = "test-secret-" + "k" * 40
    os.environ["PATCHGATE_MFA_ENCRYPTION_KEY"] = Fernet.generate_key().decode()
    return tmp


class FakeClock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t

    def advance(self, seconds: float = 31):
        self.t += seconds


class Harness:
    def __init__(self):
        import pyotp
        from fastapi.testclient import TestClient

        from backend import database, user_service
        from backend.main import app
        from crypto import signature_service

        self.pyotp, self.db_mod, self.us, self.sig = pyotp, database, user_service, signature_service
        self.client = TestClient(app)
        self.clock = FakeClock()
        user_service._now = self.clock
        self.reset()

    # ---- state ---------------------------------------------------------------
    def reset(self):
        from models import database_models as m

        self.db_mod.Base.metadata.drop_all(self.db_mod.engine)
        self.db_mod.init_db()
        from backend.config import settings

        shutil.rmtree(settings.storage_dir, ignore_errors=True)
        self.secrets, self._tokens, self.ids, self.devices = {}, {}, {}, {}
        self.keys = {}
        self.keys["alice"], pub = self.sig.generate_keypair()
        self.attacker_key, _ = self.sig.generate_keypair()
        with self.db_mod.SessionLocal() as db:
            for name, role in USERS.items():
                self.ids[name] = self.us.create_user(db, name, f"{name}@example.test", PASSWORD, role).id
            self.us.set_public_key(db, self.us.get_by_username(db, "alice"), pub)
            for name in ("carol", "erin"):
                dev = m.Device(owner_id=self.ids[name], name=f"{name}-phone", installed_version="1.0.0")
                db.add(dev)
                db.commit()
                self.devices[name] = dev.id
        return self

    # ---- auth ----------------------------------------------------------------
    def login(self, username, password=PASSWORD, otp=None):
        body = {"username": username, "password": password}
        if otp:
            body["otp"] = otp
        return self.client.post("/auth/login", json=body)

    def otp(self, username):
        self.clock.advance(31)
        return self.pyotp.TOTP(self.secrets[username]).at(int(self.clock()))

    def enroll_mfa(self, username):
        r = self.client.post("/auth/mfa/enroll", json={"username": username, "password": PASSWORD})
        assert r.status_code == 200, r.text
        self.secrets[username] = r.json()["secret"]
        r = self.client.post("/auth/mfa/confirm", json={"username": username, "password": PASSWORD, "otp": self.otp(username)})
        assert r.status_code == 200, r.text

    def token(self, username):
        if username not in self._tokens:
            if USERS[username] == "approver" and username not in self.secrets:
                self.enroll_mfa(username)
            r = self.login(username, otp=self.otp(username) if username in self.secrets else None)
            assert r.status_code == 200, r.text
            self._tokens[username] = r.json()["access_token"]
        return self._tokens[username]

    def headers(self, username):
        return {"Authorization": f"Bearer {self.token(username)}"}

    # ---- actions -------------------------------------------------------------
    def build_body(self, version, artifact=None, signer_key=None, developer="alice", signed_version=None):
        artifact = artifact if artifact is not None else f"simulated-binary-{version}".encode()
        signed = self.sig.sign_build(signer_key or self.keys["alice"], artifact, signed_version or version, developer)
        return {"version": version, "artifact_b64": base64.b64encode(artifact).decode(), "signature": signed["signature"]}

    def upload(self, version="1.1.0", user="alice", body=None, **kw):
        return self.client.post("/builds", json=body or self.build_body(version, **kw), headers=self.headers(user))

    def approve(self, build_id, user="bob"):
        return self.client.post(f"/builds/{build_id}/approve", headers=self.headers(user))

    def rollout(self, build_id, percentage=10, user="bob", **extra):
        return self.client.post("/rollouts", json={"build_id": build_id, "percentage": percentage, **extra}, headers=self.headers(user))

    def approved_build(self, version="1.1.0"):
        bid = self.upload(version).json()["id"]
        assert self.approve(bid).status_code == 200
        return bid

    def events(self, **match):
        from sqlalchemy import select
        from models.database_models import AuditEvent

        with self.db_mod.SessionLocal() as db:
            rows = db.execute(select(AuditEvent).order_by(AuditEvent.id)).scalars().all()
        return [e for e in rows if all(getattr(e, k) == v for k, v in match.items())]
