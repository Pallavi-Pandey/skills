import base64
import binascii
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from crypto import signature_service
from models.database_models import Approval, Build, User

from . import audit_service, build_service
from .config import settings
from .decision_service import audit_unavailable, authorize, request_from_identity
from .dependencies import Identity, get_client_ip, get_db, get_identity
from .policy_engine import APPROVED, DEVELOPER, PENDING, REJECTED
from .schemas import BuildUpload, DecisionBody

router = APIRouter(prefix="/builds", tags=["builds"])


def build_out(b: Build, db: Session) -> dict:
    uploader = db.get(User, b.uploader_id)
    return {
        "id": b.id, "version": b.version, "sha256": b.sha256, "status": b.status,
        "uploader_id": b.uploader_id, "uploader_username": uploader.username if uploader else "Unknown",
        "size_bytes": b.size_bytes, "key_fingerprint": b.key_fingerprint,
        "created_at": b.created_at.isoformat(),
    }


@router.post("", status_code=201)
def upload_build(
    body: BuildUpload, request: Request,
    identity: Identity = Depends(get_identity), db: Session = Depends(get_db),
):
    """Rule: build must be signed (by the uploader's trusted key) and version must be higher than current."""
    ip, user = get_client_ip(request), identity.user
    sig_ok, detail, sha, artifact = False, "not evaluated", None, None

    if user is not None and user.is_active:
        try:
            artifact = base64.b64decode(body.artifact_b64, validate=True)
        except (binascii.Error, ValueError):
            detail = "artifact is not valid base64"
        else:
            if not artifact or len(artifact) > settings.max_artifact_bytes:
                detail, artifact = "artifact is empty or too large", None
            else:
                sha = signature_service.sha256_hex(artifact)
                if not user.public_key_pem:
                    detail = "no trusted public key registered for this developer"
                else:
                    sig_ok = signature_service.verify_build(
                        user.public_key_pem, artifact, body.version, user.username, body.signature
                    )
                    detail = "signature verified" if sig_ok else "signature does not match artifact, version and developer"

    current = build_service.get_current_version(db)
    req = request_from_identity(
        identity, "build.upload", tampered_fields=body.unexpected_fields(),
        signature_valid=sig_ok, submitted_version=body.version, current_version=current,
    )
    details = {"version": body.version[:32], "current_version": current, "sha256": sha,
               "signature_check": detail, "unexpected_fields": list(body.unexpected_fields())}
    authorize(db, req, resource="build:new", ip=ip, details=details)

    storage_name, created = build_service.store_artifact(sha, artifact)
    try:
        build = Build(
            version=body.version, sha256=sha, signature=body.signature,
            key_fingerprint=signature_service.public_key_fingerprint(user.public_key_pem),
            storage_name=storage_name, size_bytes=len(artifact), uploader_id=user.id, status=PENDING,
        )
        db.add(build)
        db.flush()
        audit_service.record(
            db, actor_id=user.id, actor_role=user.role, action="build.upload.stored",
            resource=f"build:{build.id}", decision="ALLOW", code="STORED",
            reason="Build stored with status PENDING", ip=ip, details=details, commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        if created:
            build_service.remove_artifact(storage_name)
        raise audit_unavailable()
    return build_out(build, db)


@router.get("")
def list_builds(request: Request, identity: Identity = Depends(get_identity), db: Session = Depends(get_db)):
    authorize(db, request_from_identity(identity, "build.read"), resource="build:list", ip=get_client_ip(request))
    stmt = select(Build).order_by(Build.id.desc())
    if identity.user.role == DEVELOPER:
        stmt = stmt.where(Build.uploader_id == identity.user.id)
    return [build_out(b, db) for b in db.execute(stmt).scalars()]


@router.get("/{build_id}")
def get_build(build_id: int, request: Request, identity: Identity = Depends(get_identity), db: Session = Depends(get_db)):
    build = db.get(Build, build_id)
    req = request_from_identity(
        identity, "build.read", build_uploader_id=build.uploader_id if build else None,
        build_status=build.status if build else None,
    )
    authorize(db, req, resource=f"build:{build_id}", ip=get_client_ip(request))
    if build is None:
        raise HTTPException(404, "Build not found")
    return build_out(build, db)


def _decide_build(build_id, action, new_status, body, request, identity, db):
    ip = get_client_ip(request)
    build = db.get(Build, build_id)
    req = request_from_identity(
        identity, action,
        tampered_fields=body.unexpected_fields() if body else (),
        build_status=build.status if build else None,
        build_uploader_id=build.uploader_id if build else None,
        artifact_intact=build_service.artifact_intact(build) if build else None,
    )
    authorize(db, req, resource=f"build:{build_id}", ip=ip, details={"build_version": build.version if build else None})
    user = identity.user
    try:
        build.status = new_status
        db.add(Approval(build_id=build.id, approver_id=user.id, decision=new_status, reason=body.reason if body else None))
        audit_service.record(
            db, actor_id=user.id, actor_role=user.role, action=f"{action}.completed", resource=f"build:{build.id}",
            decision="ALLOW", code="STATE_CHANGED", reason=f"Build {build.version} is now {new_status}",
            ip=ip, details={"version": build.version, "sha256": build.sha256}, commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise audit_unavailable()
    return build_out(build, db)


@router.post("/{build_id}/approve")
def approve_build(
    build_id: int, request: Request, body: Optional[DecisionBody] = None,
    identity: Identity = Depends(get_identity), db: Session = Depends(get_db),
):
    """Rule: an approver cannot approve their own upload (and the build must still be PENDING)."""
    return _decide_build(build_id, "build.approve", APPROVED, body, request, identity, db)


@router.post("/{build_id}/reject")
def reject_build(
    build_id: int, request: Request, body: Optional[DecisionBody] = None,
    identity: Identity = Depends(get_identity), db: Session = Depends(get_db),
):
    return _decide_build(build_id, "build.reject", REJECTED, body, request, identity, db)
