import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError


def test_every_decision_is_recorded_allow_and_deny(h):
    h.upload("1.1.0")
    h.upload("1.0.0")
    decisions = {e.decision for e in h.events(action="build.upload")}
    assert decisions == {"ALLOW", "DENY"}


def test_chain_is_valid_for_untouched_log(h):
    h.upload("1.1.0")
    from backend import audit_service

    with h.db_mod.SessionLocal() as db:
        assert audit_service.verify_chain(db).valid


def test_database_blocks_update_and_delete(h):
    h.upload("1.1.0")
    for sql in ("DELETE FROM audit_events", "UPDATE audit_events SET decision='ALLOW'"):
        with pytest.raises(DatabaseError):
            with h.db_mod.engine.begin() as conn:
                conn.execute(text(sql))


def test_chain_detects_tampering_by_a_privileged_db_admin(h):
    h.upload("1.1.0")
    h.upload("1.0.0")  # a DENY
    from backend import audit_service

    with h.db_mod.engine.begin() as conn:  # attacker drops the trigger and rewrites history
        conn.execute(text("DROP TRIGGER audit_events_no_update"))
        conn.execute(text("UPDATE audit_events SET decision='ALLOW' WHERE decision='DENY'"))
    with h.db_mod.SessionLocal() as db:
        status = audit_service.verify_chain(db)
    assert status.valid is False and status.first_invalid_id is not None


def test_fail_closed_when_audit_cannot_be_written(h, monkeypatch):
    from backend import audit_service, decision_service

    headers = h.headers("alice")  # log in first, while auditing still works

    def boom(*a, **k):
        raise audit_service.AuditFailure("disk full")

    monkeypatch.setattr(decision_service.audit_service, "record", boom)
    r = h.client.get("/builds", headers=headers)
    assert r.status_code == 503
