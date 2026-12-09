"""Turn ORM objects into API response models."""

from sqlalchemy.orm import Session

from app.models.alert import Alert, PrecautionaryAction, RiskAssessment
from app.models.audit import AuditLog
from app.models.container import Container
from app.models.inventory import ContainerVaccineRecord
from app.models.phc import PHC
from app.models.notification import Notification
from app.models.prediction import MLPrediction
from app.models.sensor import SensorDevice, SensorReading
from app.models.user import User
from app.models.vaccine import VaccineMaster
from app.schemas.auth import MeResponse, PHCOut, TokenPair, UserOut
import json

from app.schemas.core import (
    AlertOut,
    AuditLogOut,
    ContainerOut,
    InventoryRecordOut,
    MLPredictionOut,
    NotificationOut,
    PrecautionaryActionOut,
    RiskAssessmentOut,
    SensorDeviceOut,
    SensorReadingOut,
    StorageRequirementOut,
    VaccineOut,
)
from app.services.access import assigned_phcs


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        employee_code=user.employee_code,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        phc_ids=[assignment.phc_id for assignment in user.phc_assignments],
    )


def to_phc_out(phc: PHC) -> PHCOut:
    return PHCOut.model_validate(phc)


def to_me(db: Session, user: User) -> MeResponse:
    return MeResponse(
        user=to_user_out(user),
        phcs=[to_phc_out(phc) for phc in assigned_phcs(db, user.id)],
    )


def to_token_pair(
    db: Session,
    user: User,
    access_token: str,
    refresh_token: str,
    expires_in: int,
) -> TokenPair:
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        must_change_password=user.must_change_password,
        user=to_user_out(user),
    )


def to_vaccine_out(vaccine: VaccineMaster) -> VaccineOut:
    req = (
        StorageRequirementOut.model_validate(vaccine.storage_requirement)
        if vaccine.storage_requirement is not None
        else None
    )
    return VaccineOut(
        id=vaccine.id,
        code=vaccine.code,
        name=vaccine.name,
        category=vaccine.category,
        manufacturer=vaccine.manufacturer,
        doses_per_vial=vaccine.doses_per_vial,
        is_freeze_sensitive=vaccine.is_freeze_sensitive,
        is_heat_sensitive=vaccine.is_heat_sensitive,
        is_active=vaccine.is_active,
        storage_requirement=req,
    )


def to_container_out(container: Container) -> ContainerOut:
    return ContainerOut(
        id=container.id,
        phc_id=container.phc_id,
        phc_code=container.phc.code,
        phc_name=container.phc.name,
        container_code=container.container_code,
        name=container.name,
        container_type=container.container_type,
        capacity_liters=container.capacity_liters,
        status=container.status,
        notes=container.notes,
        created_at=container.created_at,
        updated_at=container.updated_at,
    )


def to_inventory_out(record: ContainerVaccineRecord) -> InventoryRecordOut:
    vaccine = record.batch.vaccine
    req = vaccine.storage_requirement
    return InventoryRecordOut(
        id=record.id,
        phc_id=record.phc_id,
        phc_code=record.phc.code,
        phc_name=record.phc.name,
        container_id=record.container_id,
        container_code=record.container.container_code,
        container_name=record.container.name,
        vaccine_id=vaccine.id,
        vaccine_code=vaccine.code,
        vaccine_name=vaccine.name,
        vaccine_category=vaccine.category,
        min_temp_c=req.min_temp_c if req else None,
        max_temp_c=req.max_temp_c if req else None,
        batch_id=record.batch_id,
        batch_number=record.batch.batch_number,
        manufacturing_date=record.batch.manufacturing_date,
        expiry_date=record.batch.expiry_date,
        received_date=record.batch.received_date,
        quantity_doses=record.quantity_doses,
        approval_status=record.approval_status,
        submitted_by_id=record.submitted_by_id,
        submitted_by_name=record.submitted_by.full_name,
        reviewed_by_id=record.reviewed_by_id,
        reviewed_by_name=record.reviewed_by.full_name if record.reviewed_by else None,
        rejection_reason=record.rejection_reason,
        notes=record.notes,
        submitted_at=record.submitted_at,
        reviewed_at=record.reviewed_at,
    )


def to_audit_log_out(entry: AuditLog) -> AuditLogOut:
    return AuditLogOut(
        id=entry.id,
        user_id=entry.user_id,
        user_name=entry.user.full_name if entry.user else None,
        phc_id=entry.phc_id,
        action=entry.action,
        entity_type=entry.entity_type,
        entity_id=entry.entity_id,
        previous_value=entry.previous_value,
        new_value=entry.new_value,
        reason=entry.reason,
        created_at=entry.created_at,
    )


def to_sensor_device_out(device: SensorDevice) -> SensorDeviceOut:
    return SensorDeviceOut(
        id=device.id,
        phc_id=device.phc_id,
        phc_code=device.phc.code,
        container_id=device.container_id,
        container_code=device.container.container_code,
        container_name=device.container.name,
        device_code=device.device_code,
        source_type=device.source_type,
        is_online=device.is_online,
        last_seen_at=device.last_seen_at,
        has_api_key=device.api_key_hash is not None,
        api_key_issued_at=device.api_key_created_at,
        firmware_version=device.firmware_version,
    )


def to_sensor_reading_out(reading: SensorReading) -> SensorReadingOut:
    return SensorReadingOut(
        id=reading.id,
        device_id=reading.device_id,
        phc_id=reading.phc_id,
        container_id=reading.container_id,
        temperature_c=reading.temperature_c,
        humidity_pct=reading.humidity_pct,
        door_open=reading.door_open,
        power_on=reading.power_on,
        is_simulated=reading.is_simulated,
        battery_pct=reading.battery_pct,
        recorded_at=reading.recorded_at,
    )


def to_action_out(action: PrecautionaryAction) -> PrecautionaryActionOut:
    return PrecautionaryActionOut(
        id=action.id,
        alert_id=action.alert_id,
        action_code=action.action_code,
        instruction=action.instruction,
        is_done=action.is_done,
        done_at=action.done_at,
        done_by_name=action.done_by.full_name if action.done_by else None,
        created_at=action.created_at,
    )


def to_alert_out(alert: Alert) -> AlertOut:
    return AlertOut(
        id=alert.id,
        phc_id=alert.phc_id,
        phc_code=alert.phc.code,
        phc_name=alert.phc.name,
        container_id=alert.container_id,
        container_code=alert.container.container_code,
        container_name=alert.container.name,
        alert_type=alert.alert_type,
        severity=alert.severity,
        status=alert.status,
        message=alert.message,
        reading_id=alert.reading_id,
        opened_at=alert.opened_at,
        acknowledged_at=alert.acknowledged_at,
        acknowledged_by_name=alert.acknowledged_by.full_name if alert.acknowledged_by else None,
        actions=[to_action_out(action) for action in alert.actions],
    )


def to_risk_out(assessment: RiskAssessment) -> RiskAssessmentOut:
    try:
        reasons = json.loads(assessment.reasons or "[]")
    except ValueError:
        reasons = []
    return RiskAssessmentOut(
        id=assessment.id,
        phc_id=assessment.phc_id,
        phc_code=assessment.phc.code,
        container_id=assessment.container_id,
        container_code=assessment.container.container_code,
        container_name=assessment.container.name,
        score=assessment.score,
        level=assessment.level,
        reasons=reasons,
        created_at=assessment.created_at,
    )


def to_notification_out(notification: Notification) -> NotificationOut:
    return NotificationOut(
        id=notification.id,
        user_id=notification.user_id,
        phc_id=notification.phc_id,
        phc_code=notification.phc.code if notification.phc else None,
        alert_id=notification.alert_id,
        kind=notification.kind,
        title=notification.title,
        body=notification.body,
        is_read=notification.is_read,
        read_at=notification.read_at,
        created_at=notification.created_at,
    )


def to_prediction_out(pred: MLPrediction) -> MLPredictionOut:
    return MLPredictionOut(
        id=pred.id,
        phc_id=pred.phc_id,
        phc_code=pred.phc.code,
        phc_name=pred.phc.name,
        container_id=pred.container_id,
        container_code=pred.container.container_code,
        container_name=pred.container.name,
        current_temp_c=pred.current_temp_c,
        predicted_temp_c=pred.predicted_temp_c,
        predicted_fluctuation_c=pred.predicted_fluctuation_c,
        horizon_minutes=pred.horizon_minutes,
        confidence_low_c=pred.confidence_low_c,
        confidence_high_c=pred.confidence_high_c,
        model_name=pred.model_name,
        sample_count=pred.sample_count,
        mae=pred.mae,
        rmse=pred.rmse,
        is_simulated_data=pred.is_simulated_data,
        predicted_at=pred.predicted_at,
    )
