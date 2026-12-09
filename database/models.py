"""
Database models for the Smart Cold Chain Monitoring System.

Core domain: facility, user, refrigerator, device, telemetry, alert,
temperature excursion, vaccine inventory and audit trail.
"""
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db

DATETIME_FMT = "%Y-%m-%d %H:%M:%S"


def now() -> datetime:
    """Single timestamp source so SQLite and PostgreSQL behave the same."""
    return datetime.now()


def fmt(value: datetime | None) -> str | None:
    return value.strftime(DATETIME_FMT) if value else None


class Facility(db.Model):
    __tablename__ = "facilities"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    facility_type = db.Column(db.String(60), nullable=False, default="Primary Health Centre")
    address = db.Column(db.String(255))
    district = db.Column(db.String(100))
    state = db.Column(db.String(100))
    contact_phone = db.Column(db.String(30))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    refrigerators = db.relationship(
        "Refrigerator", back_populates="facility", cascade="all, delete-orphan"
    )
    users = db.relationship("User", back_populates="facility")

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "facility_type": self.facility_type,
            "address": self.address,
            "district": self.district,
            "state": self.state,
            "contact_phone": self.contact_phone,
            "is_active": self.is_active,
            "created_at": fmt(self.created_at),
        }


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(60), nullable=False, default="Operator")
    facility_id = db.Column(db.Integer, db.ForeignKey("facilities.id", ondelete="SET NULL"))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    last_login_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    facility = db.relationship("Facility", back_populates="users")

    def set_password(self, raw_password: str):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "facility_id": self.facility_id,
            "facility": self.facility.name if self.facility else None,
            "is_active": self.is_active,
            "last_login_at": fmt(self.last_login_at),
        }


class Refrigerator(db.Model):
    __tablename__ = "refrigerators"

    id = db.Column(db.Integer, primary_key=True)
    unit_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    model_type = db.Column(db.String(100), nullable=False, default="Ice-Lined Refrigerator")
    facility_id = db.Column(
        db.Integer, db.ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_min_temp = db.Column(db.Float, nullable=False, default=2.0)
    target_max_temp = db.Column(db.Float, nullable=False, default=8.0)
    capacity_liters = db.Column(db.Float, default=60.0)
    status = db.Column(db.String(40), nullable=False, default="Active", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    facility = db.relationship("Facility", back_populates="refrigerators")
    devices = db.relationship(
        "Device", back_populates="refrigerator", cascade="all, delete-orphan"
    )
    telemetry = db.relationship(
        "Telemetry", back_populates="refrigerator", cascade="all, delete-orphan"
    )
    vaccine_batches = db.relationship(
        "VaccineBatch", back_populates="refrigerator", cascade="all, delete-orphan"
    )
    alerts = db.relationship(
        "Alert", back_populates="refrigerator", cascade="all, delete-orphan"
    )
    excursions = db.relationship(
        "TemperatureExcursion", back_populates="refrigerator", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "unit_code": self.unit_code,
            "name": self.name,
            "model_type": self.model_type,
            "facility_id": self.facility_id,
            "facility_name": self.facility.name if self.facility else None,
            "target_min_temp": self.target_min_temp,
            "target_max_temp": self.target_max_temp,
            "capacity_liters": self.capacity_liters,
            "status": self.status,
            "created_at": fmt(self.created_at),
        }


class Device(db.Model):
    __tablename__ = "devices"

    id = db.Column(db.Integer, primary_key=True)
    device_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    firmware_version = db.Column(db.String(60), nullable=False, default="v2.0.0-esp32")
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bmp280_enabled = db.Column(db.Boolean, nullable=False, default=True)
    battery_enabled = db.Column(db.Boolean, nullable=False, default=False)
    last_heartbeat_at = db.Column(db.DateTime, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    refrigerator = db.relationship("Refrigerator", back_populates="devices")
    telemetry = db.relationship("Telemetry", back_populates="device")
    alerts = db.relationship("Alert", back_populates="device")

    def to_dict(self):
        return {
            "id": self.id,
            "device_uid": self.device_uid,
            "name": self.name,
            "firmware_version": self.firmware_version,
            "refrigerator_id": self.refrigerator_id,
            "bmp280_enabled": self.bmp280_enabled,
            "battery_enabled": self.battery_enabled,
            "last_heartbeat_at": fmt(self.last_heartbeat_at),
            "is_active": self.is_active,
        }


class Telemetry(db.Model):
    __tablename__ = "telemetry"
    __table_args__ = (
        db.Index("idx_telemetry_device_recorded", "device_id", "recorded_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(
        db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_at = db.Column(db.DateTime, nullable=False, default=now, index=True)
    rtc_timestamp = db.Column(db.String(32), nullable=False)
    temperature = db.Column(db.Float, nullable=False)
    humidity = db.Column(db.Float, nullable=False)
    pressure = db.Column(db.Float)
    pressure_enabled = db.Column(db.Boolean, nullable=False, default=True)
    door_status = db.Column(db.String(16), nullable=False, default="Closed")
    buzzer_active = db.Column(db.Boolean, nullable=False, default=False)
    temp_status = db.Column(db.String(32), nullable=False, default="Safe", index=True)
    battery_voltage = db.Column(db.Float)
    battery_enabled = db.Column(db.Boolean, nullable=False, default=False)
    data_source = db.Column(db.String(32), nullable=False, default="SIMULATED", index=True)

    device = db.relationship("Device", back_populates="telemetry")
    refrigerator = db.relationship("Refrigerator", back_populates="telemetry")

    def to_dict(self):
        stamp = fmt(self.recorded_at)
        return {
            "id": self.id,
            "device_id": self.device_id,
            "refrigerator_id": self.refrigerator_id,
            "timestamp": stamp,
            "recorded_at": stamp,
            "rtc_timestamp": self.rtc_timestamp,
            "temperature": self.temperature,
            "humidity": self.humidity,
            "pressure": self.pressure,
            "pressure_enabled": 1 if self.pressure_enabled else 0,
            "door_status": self.door_status,
            "buzzer_active": 1 if self.buzzer_active else 0,
            "temp_status": self.temp_status,
            "battery_voltage": self.battery_voltage,
            "battery_enabled": 1 if self.battery_enabled else 0,
            "data_source": self.data_source,
        }


class TemperatureExcursion(db.Model):
    __tablename__ = "temperature_excursions"

    id = db.Column(db.Integer, primary_key=True)
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    device_id = db.Column(
        db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    excursion_type = db.Column(db.String(30), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, default="Critical")
    started_at = db.Column(db.DateTime, nullable=False, default=now, index=True)
    ended_at = db.Column(db.DateTime)
    duration_minutes = db.Column(db.Float, nullable=False, default=0.0)
    peak_temp = db.Column(db.Float)
    min_temp = db.Column(db.Float)
    status = db.Column(db.String(20), nullable=False, default="Open", index=True)

    refrigerator = db.relationship("Refrigerator", back_populates="excursions")
    alerts = db.relationship("Alert", back_populates="excursion")

    def to_dict(self):
        return {
            "id": self.id,
            "refrigerator_id": self.refrigerator_id,
            "device_id": self.device_id,
            "excursion_type": self.excursion_type,
            "severity": self.severity,
            "started_at": fmt(self.started_at),
            "ended_at": fmt(self.ended_at),
            "duration_minutes": round(self.duration_minutes or 0.0, 2),
            "peak_temp": self.peak_temp,
            "min_temp": self.min_temp,
            "status": self.status,
        }


class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(
        db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    excursion_id = db.Column(
        db.Integer, db.ForeignKey("temperature_excursions.id", ondelete="SET NULL")
    )
    alert_type = db.Column(db.String(40), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, default="Warning", index=True)
    message = db.Column(db.Text, nullable=False)
    temperature_at_trigger = db.Column(db.Float)
    buzzer_triggered = db.Column(db.Boolean, nullable=False, default=True)
    triggered_at = db.Column(db.DateTime, nullable=False, default=now, index=True)
    rtc_timestamp = db.Column(db.String(32))
    acknowledged = db.Column(db.Boolean, nullable=False, default=False, index=True)
    acknowledged_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    acknowledged_at = db.Column(db.DateTime)
    resolved = db.Column(db.Boolean, nullable=False, default=False, index=True)
    resolved_at = db.Column(db.DateTime)

    device = db.relationship("Device", back_populates="alerts")
    refrigerator = db.relationship("Refrigerator", back_populates="alerts")
    excursion = db.relationship("TemperatureExcursion", back_populates="alerts")

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "refrigerator_id": self.refrigerator_id,
            "excursion_id": self.excursion_id,
            "alert_type": self.alert_type,
            "severity": self.severity,
            "message": self.message,
            "temperature_at_trigger": self.temperature_at_trigger,
            "buzzer_triggered": 1 if self.buzzer_triggered else 0,
            "timestamp": fmt(self.triggered_at),
            "rtc_timestamp": self.rtc_timestamp,
            "acknowledged": 1 if self.acknowledged else 0,
            "acknowledged_by_id": self.acknowledged_by_id,
            "acknowledged_at": fmt(self.acknowledged_at),
            "resolved": 1 if self.resolved else 0,
            "resolved_at": fmt(self.resolved_at),
        }


class Vaccine(db.Model):
    __tablename__ = "vaccines"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    manufacturer = db.Column(db.String(150), nullable=False)
    antigen_type = db.Column(db.String(80))
    heat_sensitivity = db.Column(db.String(30), nullable=False, default="Moderate")
    freeze_sensitivity = db.Column(db.Boolean, nullable=False, default=True)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    storage_rules = db.relationship(
        "VaccineStorageRule", back_populates="vaccine", cascade="all, delete-orphan"
    )
    batches = db.relationship(
        "VaccineBatch", back_populates="vaccine", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "manufacturer": self.manufacturer,
            "antigen_type": self.antigen_type,
            "heat_sensitivity": self.heat_sensitivity,
            "freeze_sensitivity": self.freeze_sensitivity,
            "description": self.description,
            "created_at": fmt(self.created_at),
        }


class VaccineStorageRule(db.Model):
    __tablename__ = "vaccine_storage_rules"

    id = db.Column(db.Integer, primary_key=True)
    vaccine_id = db.Column(
        db.Integer, db.ForeignKey("vaccines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    min_temp_c = db.Column(db.Float, nullable=False, default=2.0)
    max_temp_c = db.Column(db.Float, nullable=False, default=8.0)
    critical_low_c = db.Column(db.Float, nullable=False, default=0.0)
    critical_high_c = db.Column(db.Float, nullable=False, default=10.0)
    max_excursion_minutes = db.Column(db.Integer, nullable=False, default=30)
    min_humidity_pct = db.Column(db.Float, default=30.0)
    max_humidity_pct = db.Column(db.Float, default=75.0)
    notes = db.Column(db.Text)

    vaccine = db.relationship("Vaccine", back_populates="storage_rules")

    def to_dict(self):
        return {
            "id": self.id,
            "vaccine_id": self.vaccine_id,
            "vaccine_name": self.vaccine.name if self.vaccine else None,
            "min_temp_c": self.min_temp_c,
            "max_temp_c": self.max_temp_c,
            "critical_low_c": self.critical_low_c,
            "critical_high_c": self.critical_high_c,
            "max_excursion_minutes": self.max_excursion_minutes,
            "min_humidity_pct": self.min_humidity_pct,
            "max_humidity_pct": self.max_humidity_pct,
            "notes": self.notes,
        }


class VaccineBatch(db.Model):
    __tablename__ = "vaccine_batches"

    id = db.Column(db.Integer, primary_key=True)
    batch_number = db.Column(db.String(80), unique=True, nullable=False, index=True)
    vaccine_id = db.Column(
        db.Integer, db.ForeignKey("vaccines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doses_initial = db.Column(db.Integer, nullable=False, default=0)
    doses_remaining = db.Column(db.Integer, nullable=False, default=0)
    manufactured_date = db.Column(db.Date)
    expiry_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(40), nullable=False, default="In Storage")
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    vaccine = db.relationship("Vaccine", back_populates="batches")
    refrigerator = db.relationship("Refrigerator", back_populates="vaccine_batches")

    def to_dict(self):
        return {
            "id": self.id,
            "batch_number": self.batch_number,
            "vaccine_id": self.vaccine_id,
            "vaccine_name": self.vaccine.name if self.vaccine else None,
            "refrigerator_id": self.refrigerator_id,
            "refrigerator_code": self.refrigerator.unit_code if self.refrigerator else None,
            "doses_initial": self.doses_initial,
            "doses_remaining": self.doses_remaining,
            "manufactured_date": self.manufactured_date.isoformat() if self.manufactured_date else None,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "status": self.status,
        }


class HardwareConfig(db.Model):
    __tablename__ = "hardware_config"

    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(255), nullable=False)

    def to_dict(self):
        return {"key": self.key, "value": self.value}


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    action = db.Column(db.String(60), nullable=False, index=True)
    entity_type = db.Column(db.String(60), nullable=False, index=True)
    entity_id = db.Column(db.Integer)
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, nullable=False, default=now, index=True)

    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.user.username if self.user else None,
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "details": self.details,
            "ip_address": self.ip_address,
            "created_at": fmt(self.created_at),
        }
