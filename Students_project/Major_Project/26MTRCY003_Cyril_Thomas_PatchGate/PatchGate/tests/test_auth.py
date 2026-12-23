import base64
import json

import jwt


def test_password_only_approver_login_rejected(h):
    h.enroll_mfa("bob")
    assert h.login("bob").status_code == 401


def test_approver_must_enroll_before_login(h):
    assert h.login("bob").status_code == 403


def test_mfa_login_flow_and_token(h):
    h.enroll_mfa("bob")
    r = h.login("bob", otp=h.otp("bob"))
    assert r.status_code == 200 and r.json()["access_token"]
    claims = jwt.decode(r.json()["access_token"], options={"verify_signature": False})
    assert claims["mfa"] is True and claims["exp"] - claims["iat"] == 15 * 60


def test_otp_cannot_be_replayed(h):
    h.enroll_mfa("bob")
    code = h.otp("bob")
    assert h.login("bob", otp=code).status_code == 200
    assert h.login("bob", otp=code).status_code == 401


def test_mfa_cannot_be_re_enrolled(h):
    h.enroll_mfa("bob")
    r = h.client.post("/auth/mfa/enroll", json={"username": "bob", "password": "Correct-Horse-Battery-9"})
    assert r.status_code == 409


def test_mfa_secret_encrypted_at_rest(h):
    h.enroll_mfa("bob")
    from models.database_models import User

    with h.db_mod.SessionLocal() as db:
        stored = db.get(User, h.ids["bob"]).mfa_secret
    assert h.secrets["bob"] not in stored


def test_wrong_password_and_unknown_user_look_the_same(h):
    a = h.login("alice", password="wrong-password-123")
    b = h.login("nobody", password="wrong-password-123")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_lockout_after_repeated_failures(h):
    for _ in range(5):
        assert h.login("alice", password="wrong-password-123").status_code == 401
    assert h.login("alice").status_code == 429  # even the right password is refused


def test_forged_token_rejected(h):
    forged = jwt.encode({"sub": str(h.ids["alice"]), "role": "approver", "mfa": True, "iss": "patchgate",
                         "iat": 1, "exp": 9999999999}, "attacker-key-" + "x" * 40, algorithm="HS256")
    r = h.client.get("/builds", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


def test_alg_none_token_rejected(h):
    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()

    token = f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64({'sub': str(h.ids['bob']), 'role': 'approver', 'mfa': True, 'iss': 'patchgate', 'iat': 1, 'exp': 9999999999})}."
    assert h.client.get("/builds", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_deactivated_user_loses_access_immediately(h):
    token = h.token("alice")
    from models.database_models import User

    with h.db_mod.SessionLocal() as db:
        db.get(User, h.ids["alice"]).is_active = False
        db.commit()
    assert h.client.get("/builds", headers={"Authorization": f"Bearer {token}"}).status_code == 403


def test_demoted_user_token_flagged_as_tampering(h):
    token = h.token("alice")
    from models.database_models import User

    with h.db_mod.SessionLocal() as db:
        db.get(User, h.ids["alice"]).role = "app_user"
        db.commit()
    r = h.client.get("/builds", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "TOKEN_TAMPERING"
