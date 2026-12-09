"""Device keys and the hardware ingest path for the ESP32.

A device cannot sign in like a person. It sends a key in the X-Device-Key
header. The database keeps only a SHA-256 digest of that key.
"""

import hashlib
import hmac
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.db.base import ensure_utc, utcnow
from app.models.sensor import SensorDevice, SensorReading
from app.schemas.core import DeviceHeartbeatRequest, DeviceReadingRequest
from app.services.access import user_has_phc
from app.services.alerts import SENSOR_OFFLINE_AFTER, evaluate_reading
from app.services.audit import record_audit_log

KEY_PREFIX = "cck_"
KEY_BYTES = 20
PREFIX_LENGTH = 12


def _digest(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def _get_device_for_officer(db: Session, officer_id: str, device_id: str) -> SensorDevice:
    device = db.get(SensorDevice, device_id)
    if device is None:
        raise api_error(404, "SENSOR_NOT_FOUND", "Sensor device not found.")
    if not user_has_phc(db, officer_id, device.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
    return device


def issue_device_key(db: Session, officer_id: str, device_id: str) -> tuple[SensorDevice, str]:
    """Create a new key for a device and return it once, in plain text."""
    device = _get_device_for_officer(db, officer_id, device_id)
    raw_key = KEY_PREFIX + secrets.token_hex(KEY_BYTES)

    device.api_key_hash = _digest(raw_key)
    device.api_key_prefix = raw_key[:PREFIX_LENGTH]
    device.api_key_created_at = utcnow()

    record_audit_log(
        db,
        user_id=officer_id,
        phc_id=device.phc_id,
        action="DEVICE_KEY_ISSUED",
        entity_type="sensor_device",
        entity_id=device.id,
        new_value={"device_code": device.device_code, "key_prefix": device.api_key_prefix},
        reason="Device key issued for hardware ingest.",
    )
    db.commit()
    db.refresh(device)
    return device, raw_key


def revoke_device_key(db: Session, officer_id: str, device_id: str) -> SensorDevice:
    device = _get_device_for_officer(db, officer_id, device_id)
    if device.api_key_hash is None:
        raise api_error(409, "NO_DEVICE_KEY", "This device has no key to revoke.")

    device.api_key_hash = None
    device.api_key_prefix = None
    device.api_key_created_at = None

    record_audit_log(
        db,
        user_id=officer_id,
        phc_id=device.phc_id,
        action="DEVICE_KEY_REVOKED",
        entity_type="sensor_device",
        entity_id=device.id,
        previous_value={"device_code": device.device_code},
        reason="Device key revoked.",
    )
    db.commit()
    db.refresh(device)
    return device


def authenticate_device(db: Session, raw_key: str | None) -> SensorDevice:
    """Find the device that owns this key. Raise 401 when the key is not valid."""
    if not raw_key or not raw_key.startswith(KEY_PREFIX) or len(raw_key) <= PREFIX_LENGTH:
        raise api_error(401, "DEVICE_KEY_INVALID", "Send a valid X-Device-Key header.")

    device = db.scalar(
        select(SensorDevice).where(SensorDevice.api_key_prefix == raw_key[:PREFIX_LENGTH])
    )
    if device is None or device.api_key_hash is None:
        raise api_error(401, "DEVICE_KEY_INVALID", "Send a valid X-Device-Key header.")
    if not hmac.compare_digest(device.api_key_hash, _digest(raw_key)):
        raise api_error(401, "DEVICE_KEY_INVALID", "Send a valid X-Device-Key header.")
    return device


def _touch_device(device: SensorDevice, *, firmware_version: str | None, now) -> None:
    device.is_online = True
    device.last_seen_at = now
    if firmware_version:
        device.firmware_version = firmware_version.strip()[:32]


def ingest_device_reading(
    db: Session,
    device: SensorDevice,
    payload: DeviceReadingRequest,
) -> tuple[SensorReading, int]:
    """Store one hardware reading and run the same alert rules as the web path."""
    now = utcnow()
    reading = SensorReading(
        device_id=device.id,
        phc_id=device.phc_id,
        container_id=device.container_id,
        temperature_c=round(payload.temperature_c, 2),
        humidity_pct=round(payload.humidity_pct, 2),
        door_open=payload.door_open,
        power_on=payload.power_on,
        is_simulated=False,
        battery_pct=round(payload.battery_pct, 1) if payload.battery_pct is not None else None,
        recorded_at=now,
    )
    _touch_device(device, firmware_version=payload.firmware_version, now=now)
    db.add(reading)
    db.commit()
    db.refresh(reading)

    alerts = evaluate_reading(db, reading)
    return reading, len(alerts)


def record_heartbeat(
    db: Session,
    device: SensorDevice,
    payload: DeviceHeartbeatRequest | None,
) -> SensorDevice:
    """Mark the device as live without writing a reading."""
    _touch_device(
        device,
        firmware_version=payload.firmware_version if payload else None,
        now=utcnow(),
    )
    db.commit()
    db.refresh(device)
    return device


def mark_stale_devices_offline(db: Session) -> int:
    """Set is_online to False for devices that have been quiet too long."""
    now = utcnow()
    devices = db.scalars(
        select(SensorDevice).where(
            SensorDevice.is_online.is_(True),
            SensorDevice.last_seen_at.is_not(None),
        )
    ).all()

    changed = 0
    for device in devices:
        if now - ensure_utc(device.last_seen_at) > SENSOR_OFFLINE_AFTER:
            device.is_online = False
            changed += 1
    if changed:
        db.commit()
    return changed
