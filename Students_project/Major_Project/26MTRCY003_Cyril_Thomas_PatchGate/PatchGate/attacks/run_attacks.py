"""Attack simulations against PatchGate (application layer: L3, L6, L7, L8).

    python -m attacks.run_attacks

Runs in an isolated temp database. Every attack must be BLOCKED. Writes evidence to
evidence/logs/attack_results.json and attack_results.md.
"""
import base64
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.harness import PASSWORD, bootstrap_env  # noqa: E402

bootstrap_env()

from scripts.harness import Harness  # noqa: E402

import jwt  # noqa: E402
from sqlalchemy import text  # noqa: E402

h = Harness()
results = []


def attack(aid, level, name, expectation):
    def deco(fn):
        h.reset()
        try:
            observed, blocked = fn()
        except Exception as exc:  # an exception means we could not prove it was blocked
            observed, blocked = f"harness error: {exc!r}", False
        results.append({"id": aid, "level": level, "attack": name, "expected": expectation,
                        "observed": observed, "result": "BLOCKED" if blocked else "NOT BLOCKED"})
        return fn
    return deco


def denied(resp, code):
    got = resp.json().get("detail")
    got_code = got.get("code") if isinstance(got, dict) else got
    return f"HTTP {resp.status_code} {got_code}", resp.status_code in (401, 403, 409, 429) and (code is None or got_code == code)


@attack("A01", "L8", "Unsigned build upload", "403 INVALID_SIGNATURE")
def _():
    body = h.build_body("1.1.0"); body["signature"] = ""
    return denied(h.upload(body=body), "INVALID_SIGNATURE")


@attack("A02", "L6", "Build signed with attacker's key", "403 INVALID_SIGNATURE")
def _():
    return denied(h.upload("1.1.0", signer_key=h.attacker_key), "INVALID_SIGNATURE")


@attack("A03", "L6", "Artifact swapped after signing", "403 INVALID_SIGNATURE")
def _():
    body = h.build_body("1.1.0", artifact=b"legit"); body["artifact_b64"] = base64.b64encode(b"malware").decode()
    return denied(h.upload(body=body), "INVALID_SIGNATURE")


@attack("A04", "L8", "Old version re-upload (downgrade)", "403 VERSION_NOT_HIGHER")
def _():
    h.upload("1.2.0")
    return denied(h.upload("1.1.0"), "VERSION_NOT_HIGHER")


@attack("A05", "L8", "Metadata manipulation: upload claiming status=APPROVED", "403 REQUEST_TAMPERING")
def _():
    body = h.build_body("1.1.0"); body["status"] = "APPROVED"
    return denied(h.upload(body=body), "REQUEST_TAMPERING")


@attack("A06", "L8", "Developer self-approval", "403 SELF_APPROVAL")
def _():
    bid = h.upload("1.1.0").json()["id"]
    return denied(h.approve(bid, user="alice"), "SELF_APPROVAL")


@attack("A07", "L8", "100% rollout", "403 ROLLOUT_LIMIT_EXCEEDED")
def _():
    return denied(h.rollout(h.approved_build(), 100), "ROLLOUT_LIMIT_EXCEEDED")


@attack("A08", "L8", "Rollout of an unapproved build", "403 BUILD_NOT_APPROVED")
def _():
    return denied(h.rollout(h.upload("1.1.0").json()["id"], 5), "BUILD_NOT_APPROVED")


@attack("A09", "L8", "Device ID manipulation (read another user's device)", "403 OWNERSHIP_VIOLATION")
def _():
    return denied(h.client.get(f"/devices/{h.devices['carol']}", headers=h.headers("erin")), "OWNERSHIP_VIOLATION")


@attack("A10", "L3", "Forged JWT claiming approver role", "401 NO_IDENTITY")
def _():
    forged = jwt.encode({"sub": str(h.ids["alice"]), "role": "approver", "mfa": True, "iss": "patchgate",
                         "iat": 1, "exp": 9999999999}, "attacker-key-" + "x" * 40, algorithm="HS256")
    return denied(h.client.post("/builds/1/approve", headers={"Authorization": f"Bearer {forged}"}), "NO_IDENTITY")


@attack("A11", "L3", "Approver login with password only (no MFA)", "401 OTP_REQUIRED")
def _():
    h.enroll_mfa("bob")
    r = h.login("bob")
    return f"HTTP {r.status_code} {r.json()['detail']}", r.status_code == 401


@attack("A12", "L3", "Brute-force login / account lockout", "429 after 5 failures")
def _():
    for _ in range(5):
        h.login("alice", password="guess-guess-guess")
    r = h.login("alice", password=PASSWORD)
    return f"HTTP {r.status_code} (correct password refused while locked)", r.status_code == 429


@attack("A13", "L3", "Replay a used one-time code", "401 BAD_OTP")
def _():
    h.enroll_mfa("bob"); code = h.otp("bob")
    first = h.login("bob", otp=code); second = h.login("bob", otp=code)
    return f"first={first.status_code} replay={second.status_code}", first.status_code == 200 and second.status_code == 401


@attack("A14", "L6", "Tamper with stored artifact before approval", "403 ARTIFACT_TAMPERED")
def _():
    from backend.build_service import artifact_path
    from models.database_models import Build
    bid = h.upload("1.1.0").json()["id"]
    with h.db_mod.SessionLocal() as db:
        artifact_path(db.get(Build, bid).storage_name).write_bytes(b"backdoored")
    return denied(h.approve(bid), "ARTIFACT_TAMPERED")


@attack("A15", "L7", "Auditor tries to modify audit report via API", "403 AUDIT_IMMUTABLE")
def _():
    return denied(h.client.delete("/audit/report", headers=h.headers("dave")), "AUDIT_IMMUTABLE")


@attack("A16", "L7", "Direct SQL DELETE of audit events", "DB aborts: append-only")
def _():
    h.upload("1.1.0")
    try:
        with h.db_mod.engine.begin() as conn:
            conn.execute(text("DELETE FROM audit_events"))
    except Exception as exc:
        return f"database refused: {str(exc).splitlines()[0][:80]}", True
    return "rows deleted", False


@attack("A17", "L7", "Rewrite history after dropping the trigger (privileged attacker)", "Hash chain reports invalid")
def _():
    h.upload("1.1.0"); h.upload("1.0.0")
    with h.db_mod.engine.begin() as conn:
        conn.execute(text("DROP TRIGGER audit_events_no_update"))
        conn.execute(text("UPDATE audit_events SET decision='ALLOW' WHERE decision='DENY'"))
    from backend import audit_service
    with h.db_mod.SessionLocal() as db:
        s = audit_service.verify_chain(db)
    return f"chain valid={s.valid}, first bad event id={s.first_invalid_id}", (not s.valid)


PENDING_AZURE = [
    ("A18", "L4/L6", "Direct Azure Blob Storage access bypassing the application"),
    ("A19", "L7", "Disable Azure Activity Log or diagnostic settings"),
    ("A20", "L7", "Delete security logs in Azure Storage or Log Analytics"),
    ("A21", "L2", "Unauthorized Azure RBAC administration"),
    ("A22", "L5", "Outbound connection to an unapproved destination (Azure network controls)"),
]


def main():
    width = max(len(r["attack"]) for r in results)
    print(f"{'ID':<5}{'LVL':<6}{'ATTACK':<{width + 2}}{'RESULT':<13}OBSERVED")
    for r in results:
        print(f"{r['id']:<5}{r['level']:<6}{r['attack']:<{width + 2}}{r['result']:<13}{r['observed']}")
    blocked = sum(r["result"] == "BLOCKED" for r in results)
    print(f"\n{blocked}/{len(results)} application-layer attacks blocked. Azure cloud attacks pending: {len(PENDING_AZURE)}")

    out = ROOT / "evidence" / "logs"
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (out / "attack_results.json").write_text(json.dumps({"run_at": stamp, "results": results,
                                                           "pending_azure": [dict(zip(("id", "level", "attack"), p)) for p in PENDING_AZURE]}, indent=2))
    lines = [f"# PatchGate attack results ({stamp})", "", "| ID | Level | Attack | Expected | Observed | Result |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['id']} | {r['level']} | {r['attack']} | {r['expected']} | {r['observed']} | **{r['result']}** |" for r in results]
    lines += ["", "## Pending (require Azure cloud deployment)", ""] + [f"- {a} ({lv}): {n}" for a, lv, n in PENDING_AZURE]
    (out / "attack_results.md").write_text("\n".join(lines) + "\n")
    sys.exit(0 if blocked == len(results) else 1)


if __name__ == "__main__":
    main()
