"""Hardware routes for the ESP32. The device key replaces a user session."""

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.db.session import get_db
from app.models.sensor import SensorDevice
from app.schemas.core import DeviceAckOut, DeviceHeartbeatRequest, DeviceReadingRequest
from app.services.devices import authenticate_device, ingest_device_reading, record_heartbeat

router = APIRouter(prefix="/device", tags=["device"])


def current_device(
    x_device_key: str | None = Header(default=None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
) -> SensorDevice:
    return authenticate_device(db, x_device_key)


@router.post("/readings", response_model=DeviceAckOut, status_code=status.HTTP_201_CREATED)
def ingest_reading(
    payload: DeviceReadingRequest,
    device: SensorDevice = Depends(current_device),
    db: Session = Depends(get_db),
) -> DeviceAckOut:
    reading, matched = ingest_device_reading(db, device, payload)
    return DeviceAckOut(
        ok=True,
        device_code=device.device_code,
        reading_id=reading.id,
        recorded_at=reading.recorded_at,
        alerts_matched=matched,
        server_time=utcnow(),
    )


@router.post("/heartbeat", response_model=DeviceAckOut)
def heartbeat(
    payload: DeviceHeartbeatRequest | None = None,
    device: SensorDevice = Depends(current_device),
    db: Session = Depends(get_db),
) -> DeviceAckOut:
    record_heartbeat(db, device, payload)
    return DeviceAckOut(ok=True, device_code=device.device_code, server_time=utcnow())
