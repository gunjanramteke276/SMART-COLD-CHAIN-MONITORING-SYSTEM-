"""Rule-based alerting, risk scoring and precautionary actions.

No machine learning and no generative text. Every message and instruction comes
from a fixed rule table in this module.
"""

import json
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.db.base import ensure_utc, utcnow
from app.models.alert import (
    Alert,
    AlertSeverity,
    AlertStatus,
    AlertType,
    PrecautionaryAction,
    RiskAssessment,
    RiskLevel,
)
from app.models.container import Container, ContainerStatus, ContainerType
from app.models.inventory import ApprovalStatus, ContainerVaccineRecord, VaccineBatch
from app.models.sensor import SensorDevice, SensorReading
from app.models.vaccine import VaccineMaster, VaccineStorageRequirement
from app.services.access import assigned_phc_ids, user_has_phc
from app.services.notifications import notify_alert_opened, run_escalation

SENSOR_OFFLINE_AFTER = timedelta(minutes=30)

# Fixed precautionary instructions. Keyed by alert type, in a safe order.
ACTION_RULES: dict[AlertType, list[tuple[str, str]]] = {
    AlertType.TEMPERATURE_HIGH: [
        ("CHECK_DOOR", "Close the door fully and check that the seal sits tight."),
        ("CHECK_POWER", "Check that the unit has power and the cooling switch is on."),
        ("NOTIFY_OFFICER", "Tell the Medical Officer about the high temperature now."),
        ("MOVE_STOCK", "Move the vaccines to a working cold unit if the temperature stays high for 30 minutes."),
        ("RECORD_ACTION", "Write the action and the time in the cold-chain log."),
    ],
    AlertType.TEMPERATURE_LOW: [
        ("CHECK_DOOR", "Close the door fully and check that the seal sits tight."),
        ("CHECK_POWER", "Check that the unit is not set too cold and that the thermostat is correct."),
        ("NOTIFY_OFFICER", "Tell the Medical Officer about the low temperature now."),
        ("MOVE_STOCK", "Move the vaccines to a safe unit if the temperature stays low for 30 minutes."),
        ("RECORD_ACTION", "Write the action and the time in the cold-chain log."),
    ],
    AlertType.DOOR_OPEN: [
        ("CLOSE_DOOR", "Close the door at once and check that it latched."),
        ("CHECK_STOCK", "Look at the vaccines near the door for a temperature change."),
        ("RECORD_ACTION", "Write the action and the time in the cold-chain log."),
    ],
    AlertType.POWER_LOSS: [
        ("CHECK_POWER", "Check the plug, the switch and the power supply."),
        ("NOTIFY_OFFICER", "Tell the Medical Officer about the power loss now."),
        ("KEEP_DOOR_SHUT", "Keep the door shut to hold the cold air inside."),
        ("MOVE_STOCK", "Move the vaccines to a unit with power if the loss continues."),
    ],
    AlertType.SENSOR_OFFLINE: [
        ("CHECK_DEVICE", "Check the sensor cable, the battery and the Wi-Fi link."),
        ("CHECK_READINGS", "Compare the last reading time with the current time."),
        ("NOTIFY_OFFICER", "Tell the Medical Officer that the sensor is not sending data."),
    ],
}

ALERT_LABELS: dict[AlertType, str] = {
    AlertType.TEMPERATURE_HIGH: "High temperature",
    AlertType.TEMPERATURE_LOW: "Low temperature",
    AlertType.DOOR_OPEN: "Door open",
    AlertType.POWER_LOSS: "Power loss",
    AlertType.SENSOR_OFFLINE: "Sensor offline",
}


def _temperature_bands(db: Session, container: Container) -> tuple[float, float, float, float]:
    """Return (normal_low, normal_high, warning_low, warning_high) for a container."""
    if container.container_type == ContainerType.DEEP_FREEZER:
        normal_low, normal_high = -25.0, -15.0
        warning_low, warning_high = -28.0, -12.0
    else:
        normal_low, normal_high = 2.0, 8.0
        warning_low, warning_high = 1.0, 9.5

    # Narrow the safe band to the strictest approved vaccine in this container.
    requirements = list(
        db.scalars(
            select(VaccineStorageRequirement)
            .join(VaccineMaster, VaccineMaster.id == VaccineStorageRequirement.vaccine_id)
            .join(VaccineBatch, VaccineBatch.vaccine_id == VaccineMaster.id)
            .join(ContainerVaccineRecord, ContainerVaccineRecord.batch_id == VaccineBatch.id)
            .where(
                ContainerVaccineRecord.container_id == container.id,
                ContainerVaccineRecord.approval_status == ApprovalStatus.APPROVED,
            )
        ).all()
    )
    if requirements:
        strict_low = max(normal_low, max(r.min_temp_c for r in requirements))
        strict_high = min(normal_high, min(r.max_temp_c for r in requirements))
        if strict_low < strict_high:
            normal_low, normal_high = strict_low, strict_high

    return normal_low, normal_high, warning_low, warning_high


def _open_alert_types(db: Session, container_id: str) -> set[AlertType]:
    rows = db.scalars(
        select(Alert.alert_type).where(
            Alert.container_id == container_id,
            Alert.status == AlertStatus.OPEN,
        )
    ).all()
    return set(rows)


def _open_alert(db: Session, container_id: str, alert_type: AlertType) -> tuple[Alert, bool]:
    """Open one alert with its fixed precautionary actions. Reuse an open alert.

    Returns the alert and a flag that is True only when the alert is new.
    """
    existing = db.scalar(
        select(Alert).where(
            Alert.container_id == container_id,
            Alert.alert_type == alert_type,
            Alert.status == AlertStatus.OPEN,
        )
    )
    if existing is not None:
        return existing, False

    alert = Alert(
        phc_id=_container_phc_id(db, container_id),
        container_id=container_id,
        alert_type=alert_type,
        severity=AlertSeverity.WARNING,
        status=AlertStatus.OPEN,
        message=ALERT_LABELS[alert_type],
        opened_at=utcnow(),
    )
    db.add(alert)
    db.flush()
    for code, instruction in ACTION_RULES[alert_type]:
        db.add(PrecautionaryAction(alert_id=alert.id, action_code=code, instruction=instruction))
    return alert, True


def _container_phc_id(db: Session, container_id: str) -> str:
    phc_id = db.scalar(select(Container.phc_id).where(Container.id == container_id))
    if phc_id is None:
        raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
    return phc_id


def evaluate_reading(db: Session, reading: SensorReading) -> list[Alert]:
    """Check one reading against the rules and open the alerts it needs."""
    container = db.get(Container, reading.container_id)
    if container is None:
        return []

    normal_low, normal_high, warning_low, warning_high = _temperature_bands(db, container)
    temp = reading.temperature_c
    created: list[Alert] = []
    new_alerts: list[Alert] = []

    if temp > normal_high:
        alert, is_new = _open_alert(db, container.id, AlertType.TEMPERATURE_HIGH)
        if is_new:
            new_alerts.append(alert)
        alert.severity = AlertSeverity.CRITICAL if temp > warning_high else AlertSeverity.WARNING
        alert.message = (
            f"Temperature {temp:.1f} °C is above the safe limit of {normal_high:.1f} °C "
            f"on {container.container_code}."
        )
        alert.reading_id = reading.id
        created.append(alert)
    elif temp < normal_low:
        alert, is_new = _open_alert(db, container.id, AlertType.TEMPERATURE_LOW)
        if is_new:
            new_alerts.append(alert)
        alert.severity = AlertSeverity.CRITICAL if temp < warning_low else AlertSeverity.WARNING
        alert.message = (
            f"Temperature {temp:.1f} °C is below the safe limit of {normal_low:.1f} °C "
            f"on {container.container_code}."
        )
        alert.reading_id = reading.id
        created.append(alert)

    if reading.door_open:
        alert, is_new = _open_alert(db, container.id, AlertType.DOOR_OPEN)
        if is_new:
            new_alerts.append(alert)
        alert.message = f"The door of {container.container_code} is open."
        alert.reading_id = reading.id
        created.append(alert)

    if not reading.power_on:
        alert, is_new = _open_alert(db, container.id, AlertType.POWER_LOSS)
        if is_new:
            new_alerts.append(alert)
        alert.severity = AlertSeverity.CRITICAL
        alert.message = f"The power supply of {container.container_code} is off."
        alert.reading_id = reading.id
        created.append(alert)

    db.commit()
    for alert in new_alerts:
        notify_alert_opened(db, alert)
    if new_alerts:
        run_escalation(db, phc_ids=[reading.phc_id])
    return created


def _latest_reading(db: Session, device_id: str) -> SensorReading | None:
    return db.scalars(
        select(SensorReading)
        .where(SensorReading.device_id == device_id)
        .order_by(SensorReading.recorded_at.desc())
        .limit(1)
    ).first()


def _score_container(db: Session, container: Container, *, now) -> tuple[int, list[str]]:
    score = 0
    reasons: list[str] = []

    alerts = list(
        db.scalars(
            select(Alert).where(
                Alert.container_id == container.id,
                Alert.status == AlertStatus.OPEN,
            )
        ).all()
    )
    for alert in alerts:
        points = 40 if alert.severity == AlertSeverity.CRITICAL else 20
        score += points
        reasons.append(f"{ALERT_LABELS[alert.alert_type]} alert is open ({alert.severity.value.lower()}).")
    score = min(score, 60)

    device = db.scalar(select(SensorDevice).where(SensorDevice.container_id == container.id))
    reading = _latest_reading(db, device.id) if device is not None else None

    if reading is None:
        score += 10
        reasons.append("No sensor reading has arrived yet.")
        return min(score, 100), reasons

    normal_low, normal_high, warning_low, warning_high = _temperature_bands(db, container)
    if reading.temperature_c > normal_high or reading.temperature_c < normal_low:
        if reading.temperature_c > warning_high or reading.temperature_c < warning_low:
            score += 25
            reasons.append("Temperature is far outside the safe range.")
        else:
            score += 15
            reasons.append("Temperature is just outside the safe range.")
    elif reading.temperature_c > normal_high - 1.0 or reading.temperature_c < normal_low + 1.0:
        score += 5
        reasons.append("Temperature is close to the edge of the safe range.")

    if reading.door_open:
        score += 15
        reasons.append("The door is open.")

    if not reading.power_on:
        score += 25
        reasons.append("The unit has no power.")

    if device is not None and device.last_seen_at is not None:
        if now - ensure_utc(device.last_seen_at) > SENSOR_OFFLINE_AFTER:
            score += 20
            reasons.append("The sensor has not sent data for over 30 minutes.")

    if not reasons:
        reasons.append("All conditions are inside the safe limits.")

    return min(score, 100), reasons


def _risk_level(score: int) -> RiskLevel:
    if score >= 70:
        return RiskLevel.CRITICAL
    if score >= 45:
        return RiskLevel.HIGH
    if score >= 20:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def _scope_containers(db: Session, user_id: str, phc_id: str | None) -> list[Container]:
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target = [phc_id]
    else:
        target = allowed
    return list(
        db.scalars(
            select(Container)
            .where(Container.phc_id.in_(target), Container.status != ContainerStatus.DECOMMISSIONED)
            .order_by(Container.container_code)
        ).all()
    )


def run_evaluation_for_user(
    db: Session,
    user_id: str,
    *,
    phc_id: str | None = None,
) -> list[RiskAssessment]:
    """Check offline sensors and write one risk assessment per container."""
    now = utcnow()
    created: list[RiskAssessment] = []
    new_alerts: list[Alert] = []
    scope_phcs: set[str] = set()

    for container in _scope_containers(db, user_id, phc_id):
        scope_phcs.add(container.phc_id)
        device = db.scalar(select(SensorDevice).where(SensorDevice.container_id == container.id))
        if device is not None and device.last_seen_at is not None:
            if now - ensure_utc(device.last_seen_at) > SENSOR_OFFLINE_AFTER:
                alert, is_new = _open_alert(db, container.id, AlertType.SENSOR_OFFLINE)
                if is_new:
                    new_alerts.append(alert)
                alert.message = (
                    f"Sensor {device.device_code} on {container.container_code} has not sent data "
                    f"for more than 30 minutes."
                )

        score, reasons = _score_container(db, container, now=now)
        assessment = RiskAssessment(
            phc_id=container.phc_id,
            container_id=container.id,
            score=score,
            level=_risk_level(score),
            reasons=json.dumps(reasons),
        )
        db.add(assessment)
        created.append(assessment)

    db.commit()
    for alert in new_alerts:
        notify_alert_opened(db, alert)
    run_escalation(db, phc_ids=sorted(scope_phcs))
    for item in created:
        db.refresh(item)
    return created


def list_alerts_for_user(
    db: Session,
    user_id: str,
    *,
    phc_id: str | None = None,
    container_id: str | None = None,
    status: AlertStatus | None = None,
    severity: AlertSeverity | None = None,
    limit: int = 100,
) -> list[Alert]:
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target = [phc_id]
    else:
        target = allowed

    stmt = select(Alert).where(Alert.phc_id.in_(target))
    if container_id is not None:
        container = db.get(Container, container_id)
        if container is None:
            raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
        if container.phc_id not in target:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        stmt = stmt.where(Alert.container_id == container_id)
    if status is not None:
        stmt = stmt.where(Alert.status == status)
    if severity is not None:
        stmt = stmt.where(Alert.severity == severity)

    return list(db.scalars(stmt.order_by(Alert.opened_at.desc()).limit(limit)).all())


def get_alert_for_user(db: Session, user_id: str, alert_id: str) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise api_error(404, "ALERT_NOT_FOUND", "Alert not found.")
    if not user_has_phc(db, user_id, alert.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
    return alert


def acknowledge_alert(db: Session, user_id: str, alert_id: str) -> Alert:
    alert = get_alert_for_user(db, user_id, alert_id)
    if alert.status == AlertStatus.ACKNOWLEDGED:
        raise api_error(409, "ALERT_ALREADY_ACKNOWLEDGED", "This alert is already acknowledged.")
    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_at = utcnow()
    alert.acknowledged_by_id = user_id
    db.commit()
    db.refresh(alert)
    return alert


def complete_action(db: Session, user_id: str, action_id: str) -> PrecautionaryAction:
    action = db.get(PrecautionaryAction, action_id)
    if action is None:
        raise api_error(404, "ACTION_NOT_FOUND", "Precautionary action not found.")
    alert = db.get(Alert, action.alert_id)
    if alert is None or not user_has_phc(db, user_id, alert.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
    if action.is_done:
        return action
    action.is_done = True
    action.done_at = utcnow()
    action.done_by_id = user_id
    db.commit()
    db.refresh(action)
    return action


def list_latest_risk_for_user(
    db: Session,
    user_id: str,
    *,
    phc_id: str | None = None,
) -> list[RiskAssessment]:
    allowed = assigned_phc_ids(db, user_id)
    if not allowed:
        return []
    if phc_id is not None:
        if phc_id not in allowed:
            raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
        target = [phc_id]
    else:
        target = allowed

    rows = db.scalars(
        select(RiskAssessment)
        .where(RiskAssessment.phc_id.in_(target))
        .order_by(RiskAssessment.created_at.desc())
    ).all()

    latest: dict[str, RiskAssessment] = {}
    for row in rows:
        latest.setdefault(row.container_id, row)
    return list(latest.values())


def get_risk_for_container(db: Session, user_id: str, container_id: str) -> RiskAssessment:
    container = db.get(Container, container_id)
    if container is None:
        raise api_error(404, "CONTAINER_NOT_FOUND", "Container not found.")
    if not user_has_phc(db, user_id, container.phc_id):
        raise api_error(403, "PHC_FORBIDDEN", "You are not assigned to this PHC.")
    latest = db.scalars(
        select(RiskAssessment)
        .where(RiskAssessment.container_id == container_id)
        .order_by(RiskAssessment.created_at.desc())
        .limit(1)
    ).first()
    if latest is None:
        raise api_error(404, "RISK_NOT_FOUND", "No risk assessment exists for this container yet.")
    return latest
