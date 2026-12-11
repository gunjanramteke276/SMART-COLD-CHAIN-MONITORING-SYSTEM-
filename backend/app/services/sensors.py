"""Sensor device management, reading ingestion, simulation, and live monitoring."""

from datetime import datetime, timedelta
import math
import random

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.db.base import utcnow
from app.models.container import Container, ContainerStatus, ContainerType
from app.models.sensor import SensorDevice, SensorReading, SensorSourceType
from app.schemas.core import SensorDeviceCreateRequest, SensorReadingCreateRequest
from app.services.access import assigned_phc_ids, user_has_phc
from app.services.alerts import evaluate_reading
from app.services.devices import mark_stale_devices_offline


def list_sensor_devices_for_user(db: Session, user_id: str, *, phc_id: str | None = None) -> list[SensorDevice]:
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target = [phc_id]
    else:
        target = allowed

    stmt = select(SensorDevice).where(SensorDevice.phc_id.in_(target)).order_by(SensorDevice.device_code)
    return list(db.scalars(stmt).all())


def create_sensor_device(db: Session, user_id: str, payload: SensorDeviceCreateRequest) -> SensorDevice:
    container = db.get(Container, payload.container_id)
    if container is None:
        raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
    if not user_has_phc(db, user_id, container.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")

    if db.scalar(select(SensorDevice).where(SensorDevice.container_id == container.id)) is not None:
        raise api_error(409, "CONTAINER_HAS_SENSOR", "This container already has an assigned sensor device.")

    code = payload.device_code.strip().upper()
    if db.scalar(select(SensorDevice).where(SensorDevice.device_code == code)) is not None:
        raise api_error(409, "DEVICE_CODE_EXISTS", f"Device code '{code}' already exists.")

    device = SensorDevice(
        phc_id=container.phc_id,
        container_id=container.id,
        device_code=code,
        source_type=payload.source_type,
        is_online=True,
        last_seen_at=utcnow(),
    )
    db.add(device)
    db.commit()
    db.refresh(device)
    return device


def record_sensor_reading(db: Session, user_id: str, payload: SensorReadingCreateRequest) -> SensorReading:
    device = db.get(SensorDevice, payload.device_id)
    if device is None:
        raise api_error(404, "SENSOR_NOT_FOUND", "Sensor device not found.")
    if not user_has_phc(db, user_id, device.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")

    now = utcnow()
    reading = SensorReading(
        device_id=device.id,
        phc_id=device.phc_id,
        container_id=device.container_id,
        temperature_c=round(payload.temperature_c, 2),
        humidity_pct=round(payload.humidity_pct, 2),
        door_open=payload.door_open,
        power_on=payload.power_on,
        is_simulated=payload.is_simulated,
        recorded_at=now,
    )
    device.is_online = True
    device.last_seen_at = now
    db.add(reading)
    db.commit()
    db.refresh(reading)
    evaluate_reading(db, reading)
    return reading


def _storage_status(container_type: ContainerType, temp_c: float | None, is_online: bool) -> str:
    if not is_online or temp_c is None:
        return "OFFLINE"
    if container_type == ContainerType.DEEP_FREEZER:
        if -25.0 <= temp_c <= -15.0:
            return "NORMAL"
        if -28.0 <= temp_c <= -12.0:
            return "WARNING"
        return "CRITICAL"
    # Standard +2C to +8C cold chain
    if 2.0 <= temp_c <= 8.0:
        return "NORMAL"
    if 1.0 <= temp_c <= 9.5:
        return "WARNING"
    return "CRITICAL"


def get_live_status_for_user(db: Session, user_id: str, *, phc_id: str | None = None) -> list[dict]:
    mark_stale_devices_offline(db)
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target = [phc_id]
    else:
        target = allowed

    containers = list(
        db.scalars(
            select(Container)
            .where(Container.phc_id.in_(target), Container.status != ContainerStatus.DECOMMISSIONED)
            .order_by(Container.container_code)
        ).all()
    )

    devices = {
        d.container_id: d
        for d in db.scalars(select(SensorDevice).where(SensorDevice.phc_id.in_(target))).all()
    }

    results: list[dict] = []
    for cont in containers:
        device = devices.get(cont.id)
        latest = None
        if device is not None:
            latest = db.scalars(
                select(SensorReading)
                .where(SensorReading.device_id == device.id)
                .order_by(SensorReading.recorded_at.desc())
                .limit(1)
            ).first()

        is_online = bool(device and device.is_online and cont.status == ContainerStatus.ACTIVE)
        results.append(
            {
                "container_id": cont.id,
                "container_code": cont.container_code,
                "container_name": cont.name,
                "container_type": cont.container_type,
                "phc_id": cont.phc_id,
                "phc_code": cont.phc.code,
                "phc_name": cont.phc.name,
                "device_id": device.id if device else None,
                "device_code": device.device_code if device else None,
                "source_type": device.source_type if device else None,
                "is_online": is_online,
                "last_updated_at": latest.recorded_at if latest else (device.last_seen_at if device else None),
                "temperature_c": latest.temperature_c if latest else None,
                "humidity_pct": latest.humidity_pct if latest else None,
                "door_open": latest.door_open if latest else None,
                "power_on": latest.power_on if latest else None,
                "battery_pct": latest.battery_pct if latest else None,
                "is_simulated": latest.is_simulated if latest else None,
                "storage_status": _storage_status(
                    cont.container_type,
                    latest.temperature_c if latest else None,
                    is_online,
                ),
            }
        )
    return results


def list_readings_for_user(
    db: Session,
    user_id: str,
    *,
    container_id: str | None = None,
    phc_id: str | None = None,
    range_key: str = "hourly",
    limit: int = 300,
) -> list[SensorReading]:
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target = [phc_id]
    else:
        target = allowed

    stmt = select(SensorReading).where(SensorReading.phc_id.in_(target))
    if container_id is not None:
        cont = db.get(Container, container_id)
        if cont is None:
            raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
        if cont.phc_id not in target:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        stmt = stmt.where(SensorReading.container_id == container_id)

    now = utcnow()
    if range_key == "hourly":
        stmt = stmt.where(SensorReading.recorded_at >= now - timedelta(hours=24))
    elif range_key == "daily":
        stmt = stmt.where(SensorReading.recorded_at >= now - timedelta(days=7))
    elif range_key == "weekly":
        stmt = stmt.where(SensorReading.recorded_at >= now - timedelta(days=30))

    rows = list(db.scalars(stmt.order_by(SensorReading.recorded_at.desc()).limit(limit)).all())
    rows.reverse()
    return rows


def generate_simulated_readings(
    db: Session,
    user_id: str,
    *,
    phc_id: str | None = None,
    points_per_device: int = 1,
    step_minutes: int = 60,
    base_time: datetime | None = None,
) -> list[SensorReading]:
    """Generate realistic simulated readings (always marked is_simulated=True) for assigned devices."""
    devices = list_sensor_devices_for_user(db, user_id, phc_id=phc_id)
    if not devices:
        return []

    now = base_time or utcnow()
    created: list[SensorReading] = []
    rng = random.Random()

    for device in devices:
        if device.source_type != SensorSourceType.SIMULATED:
            continue
        is_freezer = device.container.container_type == ContainerType.DEEP_FREEZER
        base_temp = -19.5 if is_freezer else 4.8
        base_hum = 38.0 if is_freezer else 48.0

        for idx in range(points_per_device):
            offset = (points_per_device - 1 - idx) * step_minutes
            ts = now - timedelta(minutes=offset)
            diurnal = 0.7 * math.sin((ts.hour / 24.0) * 2 * math.pi)
            noise = rng.uniform(-0.6, 0.6)
            spike = 2.4 if rng.random() < 0.05 else 0.0
            temp = round(base_temp + diurnal + noise + spike, 2)
            hum = round(max(20.0, min(85.0, base_hum + rng.uniform(-4.0, 5.0))), 2)
            door_open = spike > 0 and rng.random() < 0.6

            reading = SensorReading(
                device_id=device.id,
                phc_id=device.phc_id,
                container_id=device.container_id,
                temperature_c=temp,
                humidity_pct=hum,
                door_open=door_open,
                power_on=True,
                is_simulated=True,
                recorded_at=ts,
            )
            db.add(reading)
            created.append(reading)

        device.is_online = True
        device.last_seen_at = now

    db.commit()
    for reading in created:
        evaluate_reading(db, reading)
    return created
