"""Append-only, hash-chained audit log. Fail-closed: if an event can't be written, the caller must refuse."""
import hashlib
import json
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models.database_models import AuditEvent

GENESIS_HASH = "0" * 64
_chain_lock = threading.Lock()  # NOTE: run a single worker process (see README)


class AuditFailure(RuntimeError):
    pass


def _canonical(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _event_hash(prev_hash: str, payload: dict) -> str:
    return hashlib.sha256((prev_hash + _canonical(payload)).encode()).hexdigest()


def _payload_of(ev: AuditEvent) -> dict:
    return {
        "timestamp": ev.timestamp, "actor_id": ev.actor_id, "actor_role": ev.actor_role,
        "action": ev.action, "resource": ev.resource, "decision": ev.decision, "code": ev.code,
        "reason": ev.reason, "ip": ev.ip, "details": ev.details,
    }


def record(
    db: Session, *, actor_id: Optional[int], actor_role: Optional[str], action: str, resource: str,
    decision: str, code: str, reason: str, ip: str, details: Optional[dict] = None, commit: bool = True,
) -> AuditEvent:
    """Write one audit event. With commit=False the caller commits it atomically with its own change."""
    try:
        with _chain_lock:
            prev = db.execute(
                select(AuditEvent.event_hash).order_by(AuditEvent.id.desc()).limit(1)
            ).scalar_one_or_none() or GENESIS_HASH
            payload = {
                "timestamp": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
                "actor_id": actor_id, "actor_role": actor_role, "action": action,
                "resource": resource[:128], "decision": decision, "code": code,
                "reason": reason[:500], "ip": ip[:64], "details": _canonical(details or {}),
            }
            ev = AuditEvent(**payload, prev_hash=prev, event_hash=_event_hash(prev, payload))
            db.add(ev)
            db.flush()
            if commit:
                db.commit()
        return ev
    except Exception as exc:
        db.rollback()
        raise AuditFailure("audit log unavailable") from exc


@dataclass
class ChainStatus:
    valid: bool
    checked: int
    first_invalid_id: Optional[int] = None


def verify_chain(db: Session) -> ChainStatus:
    prev, checked = GENESIS_HASH, 0
    for ev in db.execute(select(AuditEvent).order_by(AuditEvent.id)).scalars():
        if ev.prev_hash != prev or ev.event_hash != _event_hash(prev, _payload_of(ev)):
            return ChainStatus(False, checked, ev.id)
        prev, checked = ev.event_hash, checked + 1
    return ChainStatus(True, checked)


def query(db: Session, *, decision: Optional[str] = None, action: Optional[str] = None, limit: int = 200):
    stmt = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit)
    if decision:
        stmt = stmt.where(AuditEvent.decision == decision)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    return list(db.execute(stmt).scalars())


def summary(db: Session) -> dict:
    rows = db.execute(select(AuditEvent.decision, func.count()).group_by(AuditEvent.decision)).all()
    return {d: n for d, n in rows}


def to_dict(ev: AuditEvent) -> dict:
    return {
        "id": ev.id, "timestamp": ev.timestamp, "actor_id": ev.actor_id, "actor_role": ev.actor_role,
        "action": ev.action, "resource": ev.resource, "decision": ev.decision, "code": ev.code,
        "reason": ev.reason, "ip": ev.ip, "details": json.loads(ev.details or "{}"),
        "prev_hash": ev.prev_hash,
        "event_hash": ev.event_hash,
    }
