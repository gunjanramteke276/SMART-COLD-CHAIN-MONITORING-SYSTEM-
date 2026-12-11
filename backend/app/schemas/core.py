"""Pydantic request and response models for Phase 2 core management."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.alert import AlertSeverity, AlertStatus, AlertType, RiskLevel
from app.models.container import ContainerStatus, ContainerType
from app.models.inventory import ApprovalStatus
from app.models.notification import NotificationKind
from app.models.sensor import SensorSourceType


class PHCCreateRequest(BaseModel):
    code: str = Field(min_length=3, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=150)
    district: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    address: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=20)


class PHCUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    district: str | None = Field(default=None, min_length=2, max_length=100)
    state: str | None = Field(default=None, min_length=2, max_length=100)
    address: str | None = Field(default=None, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None


class StorageRequirementIn(BaseModel):
    min_temp_c: float = Field(ge=-90.0, le=50.0)
    max_temp_c: float = Field(ge=-90.0, le=50.0)
    ideal_temp_c: float | None = Field(default=None, ge=-90.0, le=50.0)
    min_humidity_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    max_humidity_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_ranges(self) -> "StorageRequirementIn":
        if self.min_temp_c > self.max_temp_c:
            raise ValueError("min_temp_c must not exceed max_temp_c")
        if self.ideal_temp_c is not None and not (self.min_temp_c <= self.ideal_temp_c <= self.max_temp_c):
            raise ValueError("ideal_temp_c must fall within [min_temp_c, max_temp_c]")
        if (
            self.min_humidity_pct is not None
            and self.max_humidity_pct is not None
            and self.min_humidity_pct > self.max_humidity_pct
        ):
            raise ValueError("min_humidity_pct must not exceed max_humidity_pct")
        return self


class StorageRequirementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    min_temp_c: float
    max_temp_c: float
    ideal_temp_c: float | None = None
    min_humidity_pct: float | None = None
    max_humidity_pct: float | None = None
    notes: str | None = None


class VaccineCreateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=150)
    category: str = Field(min_length=2, max_length=80)
    manufacturer: str | None = Field(default=None, max_length=150)
    doses_per_vial: int = Field(default=10, ge=1, le=1000)
    is_freeze_sensitive: bool = True
    is_heat_sensitive: bool = True
    storage_requirement: StorageRequirementIn


class VaccineUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    category: str | None = Field(default=None, min_length=2, max_length=80)
    manufacturer: str | None = Field(default=None, max_length=150)
    doses_per_vial: int | None = Field(default=None, ge=1, le=1000)
    is_freeze_sensitive: bool | None = None
    is_heat_sensitive: bool | None = None
    is_active: bool | None = None
    storage_requirement: StorageRequirementIn | None = None


class VaccineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    category: str
    manufacturer: str | None = None
    doses_per_vial: int
    is_freeze_sensitive: bool
    is_heat_sensitive: bool
    is_active: bool
    storage_requirement: StorageRequirementOut | None = None


class ContainerCreateRequest(BaseModel):
    phc_id: str = Field(min_length=1, max_length=36)
    container_code: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=150)
    container_type: ContainerType
    capacity_liters: float | None = Field(default=None, gt=0, le=10000)
    status: ContainerStatus = ContainerStatus.ACTIVE
    notes: str | None = Field(default=None, max_length=1000)


class ContainerUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    container_type: ContainerType | None = None
    capacity_liters: float | None = Field(default=None, gt=0, le=10000)
    status: ContainerStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)


class ContainerOut(BaseModel):
    id: str
    phc_id: str
    phc_code: str
    phc_name: str
    container_code: str
    name: str
    container_type: ContainerType
    capacity_liters: float | None = None
    status: ContainerStatus
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class InventoryCreateRequest(BaseModel):
    phc_id: str = Field(min_length=1, max_length=36)
    container_id: str = Field(min_length=1, max_length=36)
    vaccine_id: str = Field(min_length=1, max_length=36)
    batch_number: str = Field(min_length=2, max_length=80)
    manufacturing_date: date | None = None
    expiry_date: date
    received_date: date
    quantity_doses: int = Field(ge=1, le=1_000_000)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_dates(self) -> "InventoryCreateRequest":
        if self.manufacturing_date is not None and self.expiry_date <= self.manufacturing_date:
            raise ValueError("expiry_date must be after manufacturing_date")
        return self


class InventoryUpdateRequest(BaseModel):
    container_id: str | None = Field(default=None, min_length=1, max_length=36)
    quantity_doses: int | None = Field(default=None, ge=0, le=1_000_000)
    notes: str | None = Field(default=None, max_length=1000)
    reason: str | None = Field(default=None, max_length=500)


class InventoryApproveRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class InventoryRejectRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class AuditLogOut(BaseModel):
    id: str
    user_id: str | None = None
    user_name: str | None = None
    phc_id: str | None = None
    action: str
    entity_type: str
    entity_id: str
    previous_value: str | None = None
    new_value: str | None = None
    reason: str | None = None
    created_at: datetime


class SensorDeviceCreateRequest(BaseModel):
    container_id: str = Field(min_length=1, max_length=36)
    device_code: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    source_type: SensorSourceType = SensorSourceType.SIMULATED


class SensorDeviceOut(BaseModel):
    id: str
    phc_id: str
    phc_code: str
    container_id: str
    container_code: str
    container_name: str
    device_code: str
    source_type: SensorSourceType
    is_online: bool
    last_seen_at: datetime | None = None
    has_api_key: bool = False
    api_key_issued_at: datetime | None = None
    firmware_version: str | None = None


class DeviceKeyOut(BaseModel):
    device_id: str
    device_code: str
    api_key: str
    note: str


class DeviceReadingRequest(BaseModel):
    """One reading sent by the ESP32. The server sets the time."""

    temperature_c: float = Field(ge=-90.0, le=60.0)
    humidity_pct: float = Field(ge=0.0, le=100.0)
    door_open: bool = False
    power_on: bool = True
    battery_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    firmware_version: str | None = Field(default=None, max_length=32)


class DeviceHeartbeatRequest(BaseModel):
    firmware_version: str | None = Field(default=None, max_length=32)
    battery_pct: float | None = Field(default=None, ge=0.0, le=100.0)


class DeviceAckOut(BaseModel):
    ok: bool = True
    device_code: str
    reading_id: str | None = None
    recorded_at: datetime | None = None
    alerts_matched: int = 0
    server_time: datetime


class SensorReadingCreateRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=36)
    temperature_c: float = Field(ge=-90.0, le=60.0)
    humidity_pct: float = Field(ge=0.0, le=100.0)
    door_open: bool = False
    power_on: bool = True
    is_simulated: bool = False


class SensorReadingOut(BaseModel):
    id: str
    device_id: str
    phc_id: str
    container_id: str
    temperature_c: float
    humidity_pct: float
    door_open: bool
    power_on: bool
    is_simulated: bool
    battery_pct: float | None = None
    recorded_at: datetime


class LiveContainerStatusOut(BaseModel):
    container_id: str
    container_code: str
    container_name: str
    container_type: ContainerType
    phc_id: str
    phc_code: str
    phc_name: str
    device_id: str | None = None
    device_code: str | None = None
    source_type: SensorSourceType | None = None
    is_online: bool
    last_updated_at: datetime | None = None
    temperature_c: float | None = None
    humidity_pct: float | None = None
    door_open: bool | None = None
    power_on: bool | None = None
    battery_pct: float | None = None
    is_simulated: bool | None = None
    storage_status: str


class MLPredictionOut(BaseModel):
    id: str
    phc_id: str
    phc_code: str
    phc_name: str
    container_id: str
    container_code: str
    container_name: str
    current_temp_c: float
    predicted_temp_c: float
    predicted_fluctuation_c: float
    horizon_minutes: int
    confidence_low_c: float | None = None
    confidence_high_c: float | None = None
    model_name: str
    sample_count: int
    mae: float | None = None
    rmse: float | None = None
    is_simulated_data: bool
    predicted_at: datetime


class InventoryRecordOut(BaseModel):
    id: str
    phc_id: str
    phc_code: str
    phc_name: str
    container_id: str
    container_code: str
    container_name: str
    vaccine_id: str
    vaccine_code: str
    vaccine_name: str
    vaccine_category: str
    min_temp_c: float | None = None
    max_temp_c: float | None = None
    batch_id: str
    batch_number: str
    manufacturing_date: date | None = None
    expiry_date: date
    received_date: date
    quantity_doses: int
    approval_status: ApprovalStatus
    submitted_by_id: str
    submitted_by_name: str
    reviewed_by_id: str | None = None
    reviewed_by_name: str | None = None
    rejection_reason: str | None = None
    notes: str | None = None
    submitted_at: datetime
    reviewed_at: datetime | None = None


class PrecautionaryActionOut(BaseModel):
    id: str
    alert_id: str
    action_code: str
    instruction: str
    is_done: bool
    done_at: datetime | None = None
    done_by_name: str | None = None
    created_at: datetime


class AlertOut(BaseModel):
    id: str
    phc_id: str
    phc_code: str
    phc_name: str
    container_id: str
    container_code: str
    container_name: str
    alert_type: AlertType
    severity: AlertSeverity
    status: AlertStatus
    message: str
    reading_id: str | None = None
    opened_at: datetime
    acknowledged_at: datetime | None = None
    acknowledged_by_name: str | None = None
    actions: list[PrecautionaryActionOut] = Field(default_factory=list)


class RiskAssessmentOut(BaseModel):
    id: str
    phc_id: str
    phc_code: str
    container_id: str
    container_code: str
    container_name: str
    score: int
    level: RiskLevel
    reasons: list[str] = Field(default_factory=list)
    created_at: datetime


class NotificationOut(BaseModel):
    id: str
    user_id: str
    phc_id: str | None = None
    phc_code: str | None = None
    alert_id: str | None = None
    kind: NotificationKind
    title: str
    body: str
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class UnreadCountOut(BaseModel):
    count: int


class NotificationDigestOut(BaseModel):
    open_alerts: int
    critical_alerts: int
    high_risk_containers: int
    expiring_batches: int
    unread_notifications: int
    summary: str


class ReportTypeOut(BaseModel):
    key: str
    title: str
    description: str


class ReportSummaryItem(BaseModel):
    label: str
    value: str


class ReportPreviewOut(BaseModel):
    key: str
    title: str
    description: str
    generated_at: datetime
    filters: list[str] = Field(default_factory=list)
    summary: list[ReportSummaryItem] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    row_count: int


class InventorySummaryOut(BaseModel):
    total_records: int
    pending_count: int
    approved_count: int
    rejected_count: int
    total_approved_doses: int
    recent_records: list[InventoryRecordOut] = Field(default_factory=list)
