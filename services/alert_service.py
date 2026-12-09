"""
Alert Management & Incident Lifecycle Service.
"""
from datetime import timedelta
from extensions import db
from database.models import Alert, Device, Refrigerator, current_ts
from services.validators import NotFoundError, ValidationError
from services.audit_service import AuditService


class AlertService:
    VALID_ALERT_TYPES = {"HIGH_TEMP", "LOW_TEMP", "DOOR_OPEN", "LOW_BATTERY", "DEVICE_OFFLINE"}
    VALID_SEVERITIES = {"Critical", "Warning", "Info"}

    @staticmethod
    def create_alert(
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
        if alert_type not in AlertService.VALID_ALERT_TYPES:
            raise ValidationError(f"Invalid alert_type '{alert_type}'.")
        if severity not in AlertService.VALID_SEVERITIES:
            raise ValidationError(f"Invalid severity '{severity}'.")

        now = current_ts()
        if cooldown_seconds > 0:
            cutoff = now - timedelta(seconds=cooldown_seconds)
            recent = (
                Alert.query.filter(
                    Alert.device_id == device_id,
                    Alert.alert_type == alert_type,
                    Alert.resolved.is_(False),
                    Alert.triggered_at >= cutoff,
                )
                .order_by(Alert.id.desc())
                .first()
            )
            if recent:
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
            triggered_at=now,
            rtc_timestamp=rtc_timestamp or now.strftime("%Y-%m-%d %H:%M:%S"),
            acknowledged=False,
            resolved=False,
        )
        db.session.add(alert)
        if commit:
            db.session.commit()
        return alert

    @staticmethod
    def evaluate_device_offline(device: Device, timeout_seconds: int = 20, cooldown_seconds: int = 300):
        """Raise a cooldown limited alert when an active device stops reporting."""
        if not device or not device.is_active:
            return None
        now = current_ts()
        last_seen = device.last_heartbeat_at
        if last_seen is None:
            from services.telemetry_service import TelemetryService
            latest = TelemetryService.get_latest_reading(device_id=device.id)
            if latest and (now - latest.recorded_at).total_seconds() >= max(60, timeout_seconds * 3):
                last_seen = latest.recorded_at
        if last_seen is None or (now - last_seen).total_seconds() < timeout_seconds:
            return None
        stamp = last_seen.strftime("%Y-%m-%d %H:%M:%S")
        return AlertService.create_alert(
            device_id=device.id, refrigerator_id=device.refrigerator_id,
            alert_type="DEVICE_OFFLINE", severity="Critical",
            message=f"Device Offline Alert: {device.device_uid} has not reported since {stamp}.",
            buzzer_triggered=False, cooldown_seconds=cooldown_seconds,
        )

    @staticmethod
    def list_alerts(
        alert_type: str | None = None,
        severity: str | None = None,
        acknowledged: bool | None = None,
        resolved: bool | None = None,
        limit: int = 50,
    ):
        query = Alert.query
        if alert_type and alert_type != "ALL":
            query = query.filter(Alert.alert_type == alert_type)
        if severity and severity != "ALL":
            query = query.filter(Alert.severity == severity)
        if acknowledged is not None:
            query = query.filter(Alert.acknowledged.is_(acknowledged))
        if resolved is not None:
            query = query.filter(Alert.resolved.is_(resolved))
        return query.order_by(Alert.id.desc()).limit(limit).all()

    @staticmethod
    def get_alert(alert_id: int) -> Alert:
        alert = db.session.get(Alert, alert_id)
        if not alert:
            raise NotFoundError(f"Alert #{alert_id} not found.")
        return alert

    @staticmethod
    def acknowledge_alert(alert_id: int, user_id: int | None = None) -> Alert:
        alert = AlertService.get_alert(alert_id)
        alert.acknowledged = True
        alert.acknowledged_by_id = user_id
        alert.acknowledged_at = current_ts()
        AuditService.log(
            action="ACK_ALERT",
            entity_type="Alert",
            entity_id=alert.id,
            user_id=user_id,
            details=f"Acknowledged {alert.alert_type} alert.",
            commit=False,
        )
        db.session.commit()
        return alert

    @staticmethod
    def resolve_alert(alert_id: int, user_id: int | None = None) -> Alert:
        alert = AlertService.get_alert(alert_id)
        now = current_ts()
        if not alert.acknowledged:
            alert.acknowledged = True
            alert.acknowledged_by_id = user_id
            alert.acknowledged_at = now
        alert.resolved = True
        alert.resolved_at = now
        AuditService.log(
            action="RESOLVE_ALERT",
            entity_type="Alert",
            entity_id=alert.id,
            user_id=user_id,
            details=f"Resolved {alert.alert_type} alert.",
            commit=False,
        )
        db.session.commit()
        return alert

    @staticmethod
    def acknowledge_all(user_id: int | None = None) -> int:
        now = current_ts()
        unacked = Alert.query.filter(Alert.acknowledged.is_(False)).all()
        count = len(unacked)
        for alert in unacked:
            alert.acknowledged = True
            alert.acknowledged_by_id = user_id
            alert.acknowledged_at = now
        if count > 0:
            AuditService.log(
                action="ACK_ALL_ALERTS",
                entity_type="Alert",
                entity_id=None,
                user_id=user_id,
                details=f"Acknowledged {count} active alert(s).",
                commit=False,
            )
        db.session.commit()
        return count

    @staticmethod
    def delete_alert(alert_id: int, user_id: int | None = None):
        alert = AlertService.get_alert(alert_id)
        db.session.delete(alert)
        AuditService.log(
            action="DELETE_ALERT",
            entity_type="Alert",
            entity_id=alert_id,
            user_id=user_id,
            details=f"Deleted alert #{alert_id}.",
            commit=False,
        )
        db.session.commit()
