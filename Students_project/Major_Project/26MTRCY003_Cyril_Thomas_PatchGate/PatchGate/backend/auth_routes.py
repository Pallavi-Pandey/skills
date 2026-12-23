from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from . import audit_service, auth, user_service
from .audit_service import AuditFailure
from .decision_service import audit_unavailable
from .dependencies import get_client_ip, get_db
from .policy_engine import MFA_REQUIRED_ROLES
from .schemas import LoginRequest, MfaConfirmRequest, MfaEnrollRequest
from .user_service import AuthFailure

router = APIRouter(prefix="/auth", tags=["auth"])


def _audit(db, user, username, action, decision, code, reason, ip):
    try:
        audit_service.record(
            db, actor_id=user.id if user else None, actor_role=user.role if user else None,
            action=action, resource=f"user:{username[:64]}", decision=decision, code=code, reason=reason, ip=ip,
        )
    except AuditFailure:
        raise audit_unavailable()


def _fail(db, username, action, ip, exc: AuthFailure, user=None):
    _audit(db, user, username, action, "DENY", exc.code, exc.message, ip)
    raise HTTPException(exc.status, exc.message)


@router.post("/login")
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    user = None
    try:
        user = user_service.verify_credentials(db, body.username, body.password)
        mfa_ok = False
        if user.role in MFA_REQUIRED_ROLES:
            if not user.mfa_enabled:
                raise AuthFailure("MFA_ENROLLMENT_REQUIRED", 403, "MFA enrollment required before login")
            if not body.otp:
                raise AuthFailure("OTP_REQUIRED", 401, "One-time code required")
            user_service.verify_otp(db, user, body.otp)
            mfa_ok = True
    except AuthFailure as exc:
        _fail(db, body.username, "auth.login", ip, exc, user)

    user_service.reset_failures(db, user)
    _audit(db, user, body.username, "auth.login", "ALLOW", "ALLOW", "Login succeeded", ip)
    return {
        "access_token": auth.create_access_token(user.id, user.role, mfa_ok),
        "token_type": "bearer",
        "expires_in": 60 * 15,
        "role": user.role,
    }


@router.post("/mfa/enroll")
def mfa_enroll(body: MfaEnrollRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    user = None
    try:
        user = user_service.verify_credentials(db, body.username, body.password)
        data = user_service.begin_mfa_enrollment(db, user)
    except AuthFailure as exc:
        _fail(db, body.username, "auth.mfa.enroll", ip, exc, user)
    _audit(db, user, body.username, "auth.mfa.enroll", "ALLOW", "ALLOW", "MFA enrollment started", ip)
    return data


@router.post("/mfa/confirm")
def mfa_confirm(body: MfaConfirmRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    user = None
    try:
        user = user_service.verify_credentials(db, body.username, body.password)
        user_service.confirm_mfa_enrollment(db, user, body.otp)
    except AuthFailure as exc:
        _fail(db, body.username, "auth.mfa.confirm", ip, exc, user)
    _audit(db, user, body.username, "auth.mfa.confirm", "ALLOW", "ALLOW", "MFA enabled", ip)
    return {"mfa_enabled": True}
