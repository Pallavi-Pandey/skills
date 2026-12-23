from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from . import audit_service
from .decision_service import authorize, request_from_identity
from .dependencies import Identity, get_client_ip, get_db, get_identity

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/report")
def audit_report(
    request: Request,
    decision: Optional[str] = Query(default=None, pattern="^(ALLOW|DENY)$"),
    action: Optional[str] = Query(default=None, max_length=64),
    limit: int = Query(default=200, ge=1, le=1000),
    identity: Identity = Depends(get_identity), db: Session = Depends(get_db),
):
    """Rule: auditors can read reports; nobody can modify them through the application."""
    authorize(db, request_from_identity(identity, "audit.read"), resource="audit:report", ip=get_client_ip(request))
    chain = audit_service.verify_chain(db)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "chain": {"valid": chain.valid, "events_checked": chain.checked, "first_invalid_id": chain.first_invalid_id},
        "summary": audit_service.summary(db),
        "events": [audit_service.to_dict(e) for e in audit_service.query(db, decision=decision, action=action, limit=limit)],
    }


@router.api_route("/report", methods=["POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def audit_report_modify(request: Request, identity: Identity = Depends(get_identity), db: Session = Depends(get_db)):
    """Always denied (and audited): the application exposes no way to alter audit records."""
    authorize(db, request_from_identity(identity, "audit.modify"), resource="audit:report", ip=get_client_ip(request))
