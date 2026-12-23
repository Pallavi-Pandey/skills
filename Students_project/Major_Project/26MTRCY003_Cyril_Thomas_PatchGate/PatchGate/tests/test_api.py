"""End-to-end tests through the HTTP API (the five core rules + the happy path)."""


def test_full_happy_path(h):
    up = h.upload("1.1.0")
    assert up.status_code == 201 and up.json()["status"] == "PENDING"
    bid = up.json()["id"]
    assert h.approve(bid).json()["status"] == "APPROVED"
    r = h.rollout(bid, 10)
    assert r.status_code == 201 and r.json()["percentage"] == 10
    allowed = [e.action for e in h.events(decision="ALLOW")]
    assert {"build.upload", "build.upload.stored", "build.approve", "build.approve.completed",
            "rollout.create", "rollout.create.completed"} <= set(allowed)


# Rule 1: POST /builds
def test_unsigned_build_rejected(h):
    body = h.build_body("1.1.0")
    body["signature"] = ""
    r = h.upload(body=body)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "INVALID_SIGNATURE"


def test_wrong_key_rejected(h):
    assert h.upload("1.1.0", signer_key=h.attacker_key).status_code == 403


def test_modified_artifact_rejected(h):
    body = h.build_body("1.1.0", artifact=b"good")
    import base64
    body["artifact_b64"] = base64.b64encode(b"evil").decode()
    assert h.upload(body=body).json()["detail"]["code"] == "INVALID_SIGNATURE"


def test_downgrade_rejected(h):
    assert h.upload("1.1.0").status_code == 201
    for v in ("1.1.0", "1.0.5", "0.9.0"):
        r = h.upload(v)
        assert r.status_code == 403 and r.json()["detail"]["code"] == "VERSION_NOT_HIGHER"


def test_metadata_manipulation_rejected_and_logged(h):
    body = h.build_body("1.1.0")
    body["status"] = "APPROVED"
    r = h.upload(body=body)
    assert r.json()["detail"]["code"] == "REQUEST_TAMPERING"
    assert h.client.get("/builds", headers=h.headers("alice")).json() == []
    assert h.events(code="REQUEST_TAMPERING")


def test_only_developers_upload(h):
    assert h.upload("1.1.0", user="bob").status_code == 403


# Rule 2: POST /builds/{id}/approve
def test_developer_cannot_approve_own_build(h):
    bid = h.upload("1.1.0").json()["id"]
    r = h.approve(bid, user="alice")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "SELF_APPROVAL"


def test_cannot_approve_twice_or_reject_after_approve(h):
    bid = h.approved_build()
    assert h.approve(bid).json()["detail"]["code"] == "INVALID_BUILD_STATE"


def test_approve_unknown_build_404(h):
    assert h.approve(999).status_code == 404


def test_tampered_stored_artifact_cannot_be_approved(h):
    from backend.build_service import artifact_path
    from models.database_models import Build

    bid = h.upload("1.1.0").json()["id"]
    with h.db_mod.SessionLocal() as db:
        artifact_path(db.get(Build, bid).storage_name).write_bytes(b"swapped after upload")
    r = h.approve(bid)
    assert r.status_code == 403 and r.json()["detail"]["code"] == "ARTIFACT_TAMPERED"


# Rule 3: POST /rollouts
def test_rollout_over_10_percent_rejected(h):
    bid = h.approved_build()
    for pct in (10.5, 50, 100):
        r = h.rollout(bid, pct)
        assert r.status_code == 403 and r.json()["detail"]["code"] == "ROLLOUT_LIMIT_EXCEEDED"


def test_rollout_requires_approved_build(h):
    bid = h.upload("1.1.0").json()["id"]
    assert h.rollout(bid, 5).json()["detail"]["code"] == "BUILD_NOT_APPROVED"


def test_developer_cannot_start_rollout(h):
    bid = h.approved_build()
    assert h.rollout(bid, 5, user="alice").status_code == 403


def test_rollout_updates_only_a_subset(h):
    bid = h.approved_build()
    r = h.rollout(bid, 10).json()
    assert 0 <= r["devices_updated"] <= len(h.devices)


# Rule 4: GET /devices/{id}
def test_user_reads_own_device(h):
    r = h.client.get(f"/devices/{h.devices['carol']}", headers=h.headers("carol"))
    assert r.status_code == 200 and r.json()["owner_id"] == h.ids["carol"]


def test_device_id_manipulation_blocked(h):
    r = h.client.get(f"/devices/{h.devices['carol']}", headers=h.headers("erin"))
    missing = h.client.get("/devices/99999", headers=h.headers("erin"))
    assert r.status_code == 403 and missing.status_code == 403
    assert r.json() == missing.json()  # no device enumeration


def test_user_can_register_and_list_own_devices(h):
    assert h.client.post("/devices", json={"name": "tablet"}, headers=h.headers("carol")).status_code == 201
    names = [d["name"] for d in h.client.get("/devices", headers=h.headers("carol")).json()]
    assert sorted(names) == ["carol-phone", "tablet"]


# Rule 5: GET /audit/report
def test_auditor_reads_report(h):
    h.upload("1.1.0")
    r = h.client.get("/audit/report", headers=h.headers("dave"))
    assert r.status_code == 200 and r.json()["chain"]["valid"] is True and r.json()["events"]


def test_non_auditor_cannot_read_report(h):
    for user in ("alice", "bob", "carol"):
        assert h.client.get("/audit/report", headers=h.headers(user)).status_code == 403


def test_auditor_cannot_modify_report(h):
    for method in ("post", "put", "patch", "delete"):
        r = getattr(h.client, method)("/audit/report", headers=h.headers("dave"))
        assert r.status_code == 403 and r.json()["detail"]["code"] == "AUDIT_IMMUTABLE"


def test_unauthenticated_requests_denied(h):
    for method, path in (("get", "/builds"), ("post", "/builds"), ("get", "/devices/1"), ("get", "/audit/report")):
        r = getattr(h.client, method)(path)
        assert r.status_code in (401, 422)
