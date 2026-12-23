"""Glue between the pure policy engine and the audit log: every decision is recorded, then enforced."""
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from . import audit_service
from .audit_service import AuditFailure
from .policy_engine import Decision, PolicyRequest, evaluate


def request_from_identity(identity, action: str, **ctx) -> PolicyRequest:
    user = identity.user
    return PolicyRequest(
        action=action,
        actor_id=user.id if user else None,
        actor_role=user.role if user else None,
        actor_active=bool(user and user.is_active),
        actor_mfa_verified=identity.mfa_verified,
        identity_error=identity.error,
        token_tampered=identity.token_tampered,
        **ctx,
    )


def audit_unavailable() -> HTTPException:
    return HTTPException(503, "Audit log unavailable; request refused (fail-closed)")


def authorize(db: Session, req: PolicyRequest, *, resource: str, ip: str, details: Optional[dict] = None) -> Decision:
    """Evaluate policy, persist the decision, then allow or raise. If auditing fails, nothing proceeds."""
    decision = evaluate(req)
    try:
        audit_service.record(
            db, actor_id=req.actor_id, actor_role=req.actor_role, action=req.action, resource=resource,
            decision="ALLOW" if decision.allowed else "DENY", code=decision.code, reason=decision.reason,
            ip=ip, details=details,
        )
    except AuditFailure:
        raise audit_unavailable()
    if not decision.allowed:
        raise HTTPException(decision.http_status, detail={"decision": "DENY", "code": decision.code, "reason": decision.reason})
    return decision
