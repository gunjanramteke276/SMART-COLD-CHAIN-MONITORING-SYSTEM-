"""Alert lifecycle: create, acknowledge, resolve and device-offline checks."""
from datetime import timedelta

from flask import current_app

from database.models import Alert, Device, now
from extensions import db
from services.errors import NotFoundError, ValidationError

VALID_ALERT_TYPES = {"HIGH_TEMP", "LOW_TEMP", "DOOR_OPEN", "LOW_BATTERY", "DEVICE_OFFLINE"}
VALID_SEVERITIES = {"Critical", "Warning", "Info"}


class AlertService:
    @staticmethod
    def create(
        *,
        device_id: int,
        refrigerator_id: int,
        alert_type: str,
        severity: str,
        message: str,
        temperature_at_trigger: float | None = None,
        buzzer_triggered: bool = True,
        rtc_timestamp: str | None = None,
        excursion_id: int | None = None,
        cooldown_seconds: int = 0,
        commit: bool = True,
    ) -> Alert | None:
        if alert_type not in VALID_ALERT_TYPES:
            raise ValidationError(f"Unknown alert type '{alert_type}'.")
        if severity not in VALID_SEVERITIES:
            raise ValidationError(f"Unknown severity '{severity}'.")

        stamp = now()
        if cooldown_seconds > 0:
            cutoff = stamp - timedelta(seconds=cooldown_seconds)
            duplicate = (
                Alert.query.filter(
                    Alert.device_id == device_id,
                    Alert.alert_type == alert_type,
                    Alert.resolved.is_(False),
                    Alert.triggered_at >= cutoff,
                ).first()
            )
            if duplicate:
                return None

        alert = Alert(
            device_id=device_id,
            refrigerator_id=refrigerator_id,
            excursion_id=excursion_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            temperature_at_trigger=temperature_at_trigger,
            buzzer_triggered=buzzer_triggered,
            triggered_at=stamp,
            rtc_timestamp=rtc_timestamp or stamp.strftime("%Y-%m-%d %H:%M:%S"),
            acknowledged=False,
            resolved=False,
        )
        db.session.add(alert)
        if commit:
            db.session.commit()
        return alert

    @staticmethod
    def get(alert_id: int) -> Alert:
        alert = db.session.get(Alert, alert_id)
        if not alert:
            raise NotFoundError(f"Alert #{alert_id} not found.")
        return alert

    @staticmethod
    def list(alert_type=None, severity=None, acknowledged=None, resolved=None, limit=100):
        query = Alert.query
        if alert_type and alert_type != "ALL":
            query = query.filter(Alert.alert_type == alert_type)
        if severity and severity != "ALL":
            query = query.filter(Alert.severity == severity)
        if acknowledged is not None:
            query = query.filter(Alert.acknowledged.is_(acknowledged))
        if resolved is not None:
            query = query.filter(Alert.resolved.is_(resolved))
        return query.order_by(Alert.triggered_at.desc(), Alert.id.desc()).limit(limit).all()

    @staticmethod
    def acknowledge(alert_id: int, user_id: int | None = None) -> Alert:
        alert = AlertService.get(alert_id)
        alert.acknowledged = True
        alert.acknowledged_by_id = user_id
        alert.acknowledged_at = now()
        db.session.commit()
        return alert

    @staticmethod
    def resolve(alert_id: int, user_id: int | None = None) -> Alert:
        alert = AlertService.get(alert_id)
        stamp = now()
        if not alert.acknowledged:
            alert.acknowledged = True
            alert.acknowledged_by_id = user_id
            alert.acknowledged_at = stamp
        alert.resolved = True
        alert.resolved_at = stamp
        db.session.commit()
        return alert

    @staticmethod
    def acknowledge_all(user_id: int | None = None) -> int:
        stamp = now()
        pending = Alert.query.filter(Alert.acknowledged.is_(False)).all()
        for alert in pending:
            alert.acknowledged = True
            alert.acknowledged_by_id = user_id
            alert.acknowledged_at = stamp
        db.session.commit()
        return len(pending)

    @staticmethod
    def delete(alert_id: int):
        alert = AlertService.get(alert_id)
        db.session.delete(alert)
        db.session.commit()

    @staticmethod
    def close_open_alerts_for(excursion_id: int):
        """Mark alerts of a finished excursion as resolved."""
        stamp = now()
        for alert in Alert.query.filter(Alert.excursion_id == excursion_id).all():
            if not alert.resolved:
                alert.resolved = True
                alert.resolved_at = stamp
        db.session.flush()

    @staticmethod
    def evaluate_device_offline(device: Device, timeout_seconds: int | None = None):
        """Raise one cooldown-limited alert when an active device goes quiet."""
        if not device or not device.is_active:
            return None
        timeout = timeout_seconds or current_app.config.get("ESP32_HEARTBEAT_TIMEOUT_SEC", 20)
        last_seen = device.last_heartbeat_at
        if last_seen is None:
            return None
        if (now() - last_seen).total_seconds() < timeout:
            return None
        return AlertService.create(
            device_id=device.id,
            refrigerator_id=device.refrigerator_id,
            alert_type="DEVICE_OFFLINE",
            severity="Critical",
            message=(
                f"Device Offline Alert: {device.device_uid} has not reported since "
                f"{last_seen.strftime('%Y-%m-%d %H:%M:%S')}."
            ),
            buzzer_triggered=False,
            cooldown_seconds=300,
        )
