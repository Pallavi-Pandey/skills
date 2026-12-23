from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from models.database_models import Build, Device, Rollout, User

from . import audit_service, build_service
from .decision_service import audit_unavailable, authorize, request_from_identity
from .dependencies import Identity, get_client_ip, get_db, get_identity
from .policy_engine import parse_version
from .schemas import RolloutCreate

router = APIRouter(prefix="/rollouts", tags=["rollouts"])


def rollout_out(r: Rollout, db: Session) -> dict:
    starter = db.get(User, r.started_by)
    return {"id": r.id, "build_id": r.build_id, "started_by": r.started_by,
            "started_by_username": starter.username if starter else "Unknown", "percentage": r.percentage,
            "devices_updated": r.devices_updated, "status": r.status, "created_at": r.created_at.isoformat()}


@router.post("", status_code=201)
def create_rollout(
    body: RolloutCreate, request: Request,
    identity: Identity = Depends(get_identity), db: Session = Depends(get_db),
):
    """Rule: build must be APPROVED and the rollout may not exceed 10%."""
    ip = get_client_ip(request)
    build = db.get(Build, body.build_id)
    req = request_from_identity(
        identity, "rollout.create", tampered_fields=body.unexpected_fields(),
        build_status=build.status if build else None,
        build_uploader_id=build.uploader_id if build else None,
        artifact_intact=build_service.artifact_intact(build) if build else None,
        rollout_percentage=body.percentage,
    )
    authorize(db, req, resource=f"build:{body.build_id}", ip=ip,
              details={"requested_percentage": body.percentage})

    user, target = identity.user, parse_version(build.version)
    try:
        updated = 0
        for device in db.execute(select(Device)).scalars():
            current = parse_version(device.installed_version) or (0, 0, 0)
            if build_service.rollout_bucket(build.id, device.id) < body.percentage and current < target:
                device.installed_version = build.version
                updated += 1
        rollout = Rollout(build_id=build.id, started_by=user.id, percentage=body.percentage, devices_updated=updated)
        db.add(rollout)
        db.flush()
        audit_service.record(
            db, actor_id=user.id, actor_role=user.role, action="rollout.create.completed",
            resource=f"rollout:{rollout.id}", decision="ALLOW", code="ROLLOUT_STARTED",
            reason=f"Build {build.version} released to {body.percentage:g}% ({updated} devices)", ip=ip,
            details={"build_id": build.id, "devices_updated": updated}, commit=False,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise audit_unavailable()
    return rollout_out(rollout, db)


@router.get("")
def list_rollouts(request: Request, identity: Identity = Depends(get_identity), db: Session = Depends(get_db)):
    authorize(db, request_from_identity(identity, "rollout.read"), resource="rollout:list", ip=get_client_ip(request))
    return [rollout_out(r, db) for r in db.execute(select(Rollout).order_by(Rollout.id.desc())).scalars()]
