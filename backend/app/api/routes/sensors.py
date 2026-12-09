"""Sensor device, live monitoring, simulation, and historical reading routes."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_password_changed, require_roles
from app.api.presenters import to_sensor_device_out, to_sensor_reading_out
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.core import (
    DeviceKeyOut,
    LiveContainerStatusOut,
    SensorDeviceCreateRequest,
    SensorDeviceOut,
    SensorReadingCreateRequest,
    SensorReadingOut,
)
from app.services.devices import issue_device_key, revoke_device_key
from app.services.sensors import (
    create_sensor_device,
    generate_simulated_readings,
    get_live_status_for_user,
    list_readings_for_user,
    list_sensor_devices_for_user,
    record_sensor_reading,
)

router = APIRouter(prefix="/sensors", tags=["sensors"])


@router.get("/devices", response_model=list[SensorDeviceOut])
def get_devices(
    phc_id: str | None = Query(default=None),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[SensorDeviceOut]:
    return [to_sensor_device_out(d) for d in list_sensor_devices_for_user(db, user.id, phc_id=phc_id)]


@router.post("/devices", response_model=SensorDeviceOut, status_code=status.HTTP_201_CREATED)
def add_device(
    payload: SensorDeviceCreateRequest,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> SensorDeviceOut:
    return to_sensor_device_out(create_sensor_device(db, officer.id, payload))


@router.post("/devices/{device_id}/key", response_model=DeviceKeyOut, status_code=status.HTTP_201_CREATED)
def create_device_key(
    device_id: str,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> DeviceKeyOut:
    device, raw_key = issue_device_key(db, officer.id, device_id)
    return DeviceKeyOut(
        device_id=device.id,
        device_code=device.device_code,
        api_key=raw_key,
        note="Copy this key now. It is shown one time only.",
    )


@router.delete("/devices/{device_id}/key", response_model=SensorDeviceOut)
def delete_device_key(
    device_id: str,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> SensorDeviceOut:
    return to_sensor_device_out(revoke_device_key(db, officer.id, device_id))


@router.get("/live", response_model=list[LiveContainerStatusOut])
def get_live_monitoring(
    phc_id: str | None = Query(default=None),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[LiveContainerStatusOut]:
    rows = get_live_status_for_user(db, user.id, phc_id=phc_id)
    return [LiveContainerStatusOut(**row) for row in rows]


@router.get("/readings", response_model=list[SensorReadingOut])
def get_readings(
    container_id: str | None = Query(default=None),
    phc_id: str | None = Query(default=None),
    range_key: str = Query(default="hourly", alias="range", pattern=r"^(hourly|daily|weekly|all)$"),
    limit: int = Query(default=300, ge=1, le=1000),
    user: User = Depends(require_password_changed),
    db: Session = Depends(get_db),
) -> list[SensorReadingOut]:
    rows = list_readings_for_user(
        db,
        user.id,
        container_id=container_id,
        phc_id=phc_id,
        range_key=range_key,
        limit=limit,
    )
    return [to_sensor_reading_out(r) for r in rows]


@router.post("/readings", response_model=SensorReadingOut, status_code=status.HTTP_201_CREATED)
def ingest_reading(
    payload: SensorReadingCreateRequest,
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> SensorReadingOut:
    return to_sensor_reading_out(record_sensor_reading(db, officer.id, payload))


@router.post("/simulate", response_model=list[SensorReadingOut], status_code=status.HTTP_201_CREATED)
def simulate_readings(
    phc_id: str | None = Query(default=None),
    points_per_device: int = Query(default=1, ge=1, le=72),
    officer: User = Depends(require_roles(Role.MEDICAL_OFFICER)),
    db: Session = Depends(get_db),
) -> list[SensorReadingOut]:
    rows = generate_simulated_readings(
        db,
        officer.id,
        phc_id=phc_id,
        points_per_device=points_per_device,
    )
    return [to_sensor_reading_out(r) for r in rows]
