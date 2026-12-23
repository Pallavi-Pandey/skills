from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from models.database_models import Device

from .config import settings
from .decision_service import authorize, request_from_identity
from .dependencies import Identity, get_client_ip, get_db, get_identity
from .schemas import DeviceCreate

router = APIRouter(prefix="/devices", tags=["devices"])


def device_out(d: Device) -> dict:
    return {"id": d.id, "owner_id": d.owner_id, "name": d.name, "installed_version": d.installed_version}


@router.post("", status_code=201)
def register_device(body: DeviceCreate, request: Request, identity: Identity = Depends(get_identity), db: Session = Depends(get_db)):
    authorize(db, request_from_identity(identity, "device.register", tampered_fields=body.unexpected_fields()),
              resource="device:new", ip=get_client_ip(request))
    device = Device(owner_id=identity.user.id, name=body.name, installed_version=settings.baseline_version)
    db.add(device)
    db.commit()
    return device_out(device)


@router.get("")
def list_my_devices(request: Request, identity: Identity = Depends(get_identity), db: Session = Depends(get_db)):
    authorize(db, request_from_identity(identity, "device.list"), resource="device:list", ip=get_client_ip(request))
    rows = db.execute(select(Device).where(Device.owner_id == identity.user.id)).scalars()
    return [device_out(d) for d in rows]


@router.get("/{device_id}")
def get_device(device_id: int, request: Request, identity: Identity = Depends(get_identity), db: Session = Depends(get_db)):
    """Rule: a user can only read their own device. Missing and foreign devices look identical (no enumeration)."""
    device = db.get(Device, device_id)
    req = request_from_identity(identity, "device.read", resource_owner_id=device.owner_id if device else None)
    authorize(db, req, resource=f"device:{device_id}", ip=get_client_ip(request))
    return device_out(device)
