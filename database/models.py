"""
SQLAlchemy ORM Models for the Smart Cold Chain Monitoring System.
PostgreSQL-compatible and SQLite-compatible relational schema covering all 14 domain entities.
"""
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db


def current_ts() -> datetime:
    """Return consistent local timestamp for both SQLite and PostgreSQL DateTime columns."""
    return datetime.now()


class TimestampMixin:
    """Reusable created_at / updated_at timestamp columns."""
    created_at = db.Column(db.DateTime, nullable=False, default=current_ts, index=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=current_ts, onupdate=current_ts
    )


# ---------------------------------------------------------------------------
# 1. Facilities
# ---------------------------------------------------------------------------
class Facility(TimestampMixin, db.Model):
    __tablename__ = "facilities"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    facility_type = db.Column(db.String(60), nullable=False, default="Primary Health Centre")
    address = db.Column(db.String(255), nullable=True)
    district = db.Column(db.String(100), nullable=True)
    state = db.Column(db.String(100), nullable=True)
    contact_phone = db.Column(db.String(30), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)

    users = db.relationship("User", back_populates="facility_ref", lazy="dynamic")
    refrigerators = db.relationship(
        "Refrigerator", back_populates="facility", lazy="dynamic", cascade="all, delete-orphan"
    )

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
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
            "updated_at": self.updated_at.strftime("%Y-%m-%d %H:%M:%S") if self.updated_at else None,
        }


# ---------------------------------------------------------------------------
# 2. Users
# ---------------------------------------------------------------------------
class User(TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(60), nullable=False, index=True)
    facility_id = db.Column(
        db.Integer, db.ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True, index=True
    )
    facility_name = db.Column(db.String(150), nullable=False, default="Primary Health Centre")
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    last_login_at = db.Column(db.DateTime, nullable=True)

    facility_ref = db.relationship("Facility", back_populates="users")
    acknowledged_alerts = db.relationship(
        "Alert", back_populates="acknowledged_by", foreign_keys="Alert.acknowledged_by_id", lazy="dynamic"
    )
    corrective_actions = db.relationship(
        "CorrectiveAction", back_populates="performed_by", lazy="dynamic"
    )
    risk_assessments = db.relationship(
        "RiskAssessment", back_populates="assessed_by", lazy="dynamic"
    )
    audit_logs = db.relationship("AuditLog", back_populates="user", lazy="dynamic")

    def set_password(self, raw_password: str):
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        if self.password_hash.startswith(("pbkdf2:", "scrypt:")):
            return check_password_hash(self.password_hash, raw_password)
        # Legacy fallback only if an unmigrated plaintext string is present
        return self.password_hash == raw_password

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "facility_id": self.facility_id,
            "facility": self.facility_ref.name if self.facility_ref else self.facility_name,
            "is_active": self.is_active,
            "last_login_at": self.last_login_at.strftime("%Y-%m-%d %H:%M:%S") if self.last_login_at else None,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# 3. Refrigerators
# ---------------------------------------------------------------------------
class Refrigerator(TimestampMixin, db.Model):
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
    capacity_liters = db.Column(db.Float, nullable=True, default=60.0)
    status = db.Column(db.String(40), nullable=False, default="Active", index=True)

    facility = db.relationship("Facility", back_populates="refrigerators")
    devices = db.relationship(
        "Device", back_populates="refrigerator", lazy="dynamic", cascade="all, delete-orphan"
    )
    telemetry = db.relationship(
        "Telemetry", back_populates="refrigerator", lazy="dynamic", cascade="all, delete-orphan"
    )
    vaccine_batches = db.relationship(
        "VaccineBatch", back_populates="refrigerator", lazy="dynamic", cascade="all, delete-orphan"
    )
    temperature_excursions = db.relationship(
        "TemperatureExcursion", back_populates="refrigerator", lazy="dynamic", cascade="all, delete-orphan"
    )
    risk_assessments = db.relationship(
        "RiskAssessment", back_populates="refrigerator", lazy="dynamic", cascade="all, delete-orphan"
    )
    alerts = db.relationship(
        "Alert", back_populates="refrigerator", lazy="dynamic", cascade="all, delete-orphan"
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
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# 4. Devices
# ---------------------------------------------------------------------------
class Device(TimestampMixin, db.Model):
    __tablename__ = "devices"

    id = db.Column(db.Integer, primary_key=True)
    device_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    firmware_version = db.Column(db.String(60), nullable=False, default="v1.4.0-esp32-core")
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    api_key_hash = db.Column(db.String(255), nullable=True)
    bmp280_enabled = db.Column(db.Boolean, nullable=False, default=True)
    battery_enabled = db.Column(db.Boolean, nullable=False, default=False)
    last_heartbeat_at = db.Column(db.DateTime, nullable=True, index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)

    refrigerator = db.relationship("Refrigerator", back_populates="devices")
    sensors = db.relationship(
        "Sensor", back_populates="device", lazy="dynamic", cascade="all, delete-orphan"
    )
    telemetry = db.relationship("Telemetry", back_populates="device", lazy="dynamic")
    temperature_excursions = db.relationship(
        "TemperatureExcursion", back_populates="device", lazy="dynamic"
    )
    alerts = db.relationship("Alert", back_populates="device", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "device_uid": self.device_uid,
            "name": self.name,
            "firmware_version": self.firmware_version,
            "refrigerator_id": self.refrigerator_id,
            "bmp280_enabled": self.bmp280_enabled,
            "battery_enabled": self.battery_enabled,
            "last_heartbeat_at": (
                self.last_heartbeat_at.strftime("%Y-%m-%d %H:%M:%S")
                if self.last_heartbeat_at
                else None
            ),
            "is_active": self.is_active,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# 5. Sensors
# ---------------------------------------------------------------------------
class Sensor(TimestampMixin, db.Model):
    __tablename__ = "sensors"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(
        db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sensor_code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    sensor_type = db.Column(db.String(40), nullable=False, index=True)
    hardware_model = db.Column(db.String(60), nullable=False)
    interface_bus = db.Column(db.String(80), nullable=False)
    unit = db.Column(db.String(20), nullable=False)
    is_enabled = db.Column(db.Boolean, nullable=False, default=True, index=True)
    calibration_offset = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(40), nullable=False, default="Active")

    device = db.relationship("Device", back_populates="sensors")

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "sensor_code": self.sensor_code,
            "sensor_type": self.sensor_type,
            "hardware_model": self.hardware_model,
            "interface_bus": self.interface_bus,
            "unit": self.unit,
            "is_enabled": self.is_enabled,
            "calibration_offset": self.calibration_offset,
            "status": self.status,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# 6. Telemetry
# ---------------------------------------------------------------------------
class Telemetry(db.Model):
    __tablename__ = "telemetry"
    __table_args__ = (
        db.Index("idx_telemetry_device_recorded", "device_id", "recorded_at"),
        db.Index("idx_telemetry_refrig_recorded", "refrigerator_id", "recorded_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(
        db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recorded_at = db.Column(db.DateTime, nullable=False, default=current_ts, index=True)
    rtc_timestamp = db.Column(db.String(32), nullable=False, index=True)
    temperature = db.Column(db.Float, nullable=False)
    humidity = db.Column(db.Float, nullable=False)
    pressure = db.Column(db.Float, nullable=True)
    pressure_enabled = db.Column(db.Boolean, nullable=False, default=True)
    door_status = db.Column(db.String(16), nullable=False, default="Closed")
    buzzer_active = db.Column(db.Boolean, nullable=False, default=False)
    temp_status = db.Column(db.String(32), nullable=False, index=True)
    battery_voltage = db.Column(db.Float, nullable=True)
    battery_enabled = db.Column(db.Boolean, nullable=False, default=False)
    data_source = db.Column(db.String(32), nullable=False, default="SIMULATED", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=current_ts)

    device = db.relationship("Device", back_populates="telemetry")
    refrigerator = db.relationship("Refrigerator", back_populates="telemetry")

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "refrigerator_id": self.refrigerator_id,
            "timestamp": self.recorded_at.strftime("%Y-%m-%d %H:%M:%S") if self.recorded_at else None,
            "recorded_at": self.recorded_at.strftime("%Y-%m-%d %H:%M:%S") if self.recorded_at else None,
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


# ---------------------------------------------------------------------------
# 7. Vaccines
# ---------------------------------------------------------------------------
class Vaccine(TimestampMixin, db.Model):
    __tablename__ = "vaccines"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    manufacturer = db.Column(db.String(150), nullable=False)
    antigen_type = db.Column(db.String(80), nullable=True)
    heat_sensitivity = db.Column(db.String(30), nullable=False, default="Moderate")
    freeze_sensitivity = db.Column(db.Boolean, nullable=False, default=True)
    description = db.Column(db.Text, nullable=True)

    storage_rules = db.relationship(
        "VaccineStorageRule", back_populates="vaccine", lazy="dynamic", cascade="all, delete-orphan"
    )
    batches = db.relationship(
        "VaccineBatch", back_populates="vaccine", lazy="dynamic", cascade="all, delete-orphan"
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
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# 8. Vaccine Storage Rules
# ---------------------------------------------------------------------------
class VaccineStorageRule(TimestampMixin, db.Model):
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
    min_humidity_pct = db.Column(db.Float, nullable=True, default=30.0)
    max_humidity_pct = db.Column(db.Float, nullable=True, default=75.0)
    notes = db.Column(db.Text, nullable=True)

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
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# 9. Vaccine Batches
# ---------------------------------------------------------------------------
class VaccineBatch(TimestampMixin, db.Model):
    __tablename__ = "vaccine_batches"

    id = db.Column(db.Integer, primary_key=True)
    batch_number = db.Column(db.String(80), unique=True, nullable=False, index=True)
    vaccine_id = db.Column(
        db.Integer, db.ForeignKey("vaccines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doses_initial = db.Column(db.Integer, nullable=False)
    doses_remaining = db.Column(db.Integer, nullable=False)
    manufactured_date = db.Column(db.Date, nullable=True)
    expiry_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(40), nullable=False, default="In Storage", index=True)

    vaccine = db.relationship("Vaccine", back_populates="batches")
    refrigerator = db.relationship("Refrigerator", back_populates="vaccine_batches")
    risk_assessments = db.relationship(
        "RiskAssessment", back_populates="vaccine_batch", lazy="dynamic"
    )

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
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# 10. Temperature Excursions
# ---------------------------------------------------------------------------
class TemperatureExcursion(TimestampMixin, db.Model):
    __tablename__ = "temperature_excursions"
    __table_args__ = (
        db.Index("idx_excursion_status_started", "status", "started_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    device_id = db.Column(
        db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    excursion_type = db.Column(db.String(30), nullable=False, index=True)  # HIGH_TEMP / LOW_TEMP
    severity = db.Column(db.String(20), nullable=False, default="Critical")
    started_at = db.Column(db.DateTime, nullable=False, default=current_ts, index=True)
    ended_at = db.Column(db.DateTime, nullable=True)
    duration_minutes = db.Column(db.Float, nullable=False, default=0.0)
    peak_temp = db.Column(db.Float, nullable=True)
    min_temp = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="Open", index=True)
    telemetry_start_id = db.Column(
        db.Integer, db.ForeignKey("telemetry.id", ondelete="SET NULL"), nullable=True
    )

    refrigerator = db.relationship("Refrigerator", back_populates="temperature_excursions")
    device = db.relationship("Device", back_populates="temperature_excursions")
    alerts = db.relationship("Alert", back_populates="excursion", lazy="dynamic")
    risk_assessments = db.relationship("RiskAssessment", back_populates="excursion", lazy="dynamic")
    corrective_actions = db.relationship(
        "CorrectiveAction", back_populates="excursion", lazy="dynamic"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "refrigerator_id": self.refrigerator_id,
            "device_id": self.device_id,
            "excursion_type": self.excursion_type,
            "severity": self.severity,
            "started_at": self.started_at.strftime("%Y-%m-%d %H:%M:%S") if self.started_at else None,
            "ended_at": self.ended_at.strftime("%Y-%m-%d %H:%M:%S") if self.ended_at else None,
            "duration_minutes": round(self.duration_minutes, 2),
            "peak_temp": self.peak_temp,
            "min_temp": self.min_temp,
            "status": self.status,
            "telemetry_start_id": self.telemetry_start_id,
        }


# ---------------------------------------------------------------------------
# 11. Risk Assessments (Data model + CRUD; AI prediction excluded in Phase 2)
# ---------------------------------------------------------------------------
class RiskAssessment(db.Model):
    __tablename__ = "risk_assessments"

    id = db.Column(db.Integer, primary_key=True)
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vaccine_batch_id = db.Column(
        db.Integer, db.ForeignKey("vaccine_batches.id", ondelete="SET NULL"), nullable=True, index=True
    )
    excursion_id = db.Column(
        db.Integer,
        db.ForeignKey("temperature_excursions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assessed_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    risk_level = db.Column(db.String(30), nullable=False, index=True)  # Low / Moderate / High / Critical
    risk_score = db.Column(db.Float, nullable=False, default=0.0)
    assessment_method = db.Column(db.String(40), nullable=False, default="RULE_BASED")
    summary = db.Column(db.Text, nullable=False)
    recommendation = db.Column(db.Text, nullable=True)
    assessed_at = db.Column(db.DateTime, nullable=False, default=current_ts, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=current_ts)

    refrigerator = db.relationship("Refrigerator", back_populates="risk_assessments")
    vaccine_batch = db.relationship("VaccineBatch", back_populates="risk_assessments")
    excursion = db.relationship("TemperatureExcursion", back_populates="risk_assessments")
    assessed_by = db.relationship("User", back_populates="risk_assessments")

    def to_dict(self):
        return {
            "id": self.id,
            "refrigerator_id": self.refrigerator_id,
            "vaccine_batch_id": self.vaccine_batch_id,
            "excursion_id": self.excursion_id,
            "assessed_by_id": self.assessed_by_id,
            "risk_level": self.risk_level,
            "risk_score": self.risk_score,
            "assessment_method": self.assessment_method,
            "summary": self.summary,
            "recommendation": self.recommendation,
            "assessed_at": self.assessed_at.strftime("%Y-%m-%d %H:%M:%S") if self.assessed_at else None,
        }


# ---------------------------------------------------------------------------
# 12. Alerts
# ---------------------------------------------------------------------------
class Alert(db.Model):
    __tablename__ = "alerts"
    __table_args__ = (
        db.Index("idx_alerts_ack_triggered", "acknowledged", "triggered_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(
        db.Integer, db.ForeignKey("devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    refrigerator_id = db.Column(
        db.Integer, db.ForeignKey("refrigerators.id", ondelete="CASCADE"), nullable=False, index=True
    )
    excursion_id = db.Column(
        db.Integer,
        db.ForeignKey("temperature_excursions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    alert_type = db.Column(db.String(40), nullable=False, index=True)
    severity = db.Column(db.String(20), nullable=False, index=True)
    message = db.Column(db.Text, nullable=False)
    temperature_at_trigger = db.Column(db.Float, nullable=True)
    buzzer_triggered = db.Column(db.Boolean, nullable=False, default=True)
    triggered_at = db.Column(db.DateTime, nullable=False, default=current_ts, index=True)
    rtc_timestamp = db.Column(db.String(32), nullable=True)
    acknowledged = db.Column(db.Boolean, nullable=False, default=False, index=True)
    acknowledged_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    acknowledged_at = db.Column(db.DateTime, nullable=True)
    resolved = db.Column(db.Boolean, nullable=False, default=False, index=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=current_ts)

    device = db.relationship("Device", back_populates="alerts")
    refrigerator = db.relationship("Refrigerator", back_populates="alerts")
    excursion = db.relationship("TemperatureExcursion", back_populates="alerts")
    acknowledged_by = db.relationship("User", back_populates="acknowledged_alerts")
    corrective_actions = db.relationship(
        "CorrectiveAction", back_populates="alert", lazy="dynamic"
    )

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
            "timestamp": self.triggered_at.strftime("%Y-%m-%d %H:%M:%S") if self.triggered_at else None,
            "rtc_timestamp": self.rtc_timestamp,
            "acknowledged": 1 if self.acknowledged else 0,
            "acknowledged_by_id": self.acknowledged_by_id,
            "acknowledged_at": (
                self.acknowledged_at.strftime("%Y-%m-%d %H:%M:%S")
                if self.acknowledged_at
                else None
            ),
            "resolved": 1 if self.resolved else 0,
            "resolved_at": (
                self.resolved_at.strftime("%Y-%m-%d %H:%M:%S") if self.resolved_at else None
            ),
        }


# ---------------------------------------------------------------------------
# 13. Corrective Actions
# ---------------------------------------------------------------------------
class CorrectiveAction(TimestampMixin, db.Model):
    __tablename__ = "corrective_actions"

    id = db.Column(db.Integer, primary_key=True)
    alert_id = db.Column(
        db.Integer, db.ForeignKey("alerts.id", ondelete="SET NULL"), nullable=True, index=True
    )
    excursion_id = db.Column(
        db.Integer,
        db.ForeignKey("temperature_excursions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    performed_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action_type = db.Column(db.String(60), nullable=False, index=True)
    notes = db.Column(db.Text, nullable=False)
    outcome = db.Column(db.String(30), nullable=False, default="Pending", index=True)
    performed_at = db.Column(db.DateTime, nullable=False, default=current_ts, index=True)

    alert = db.relationship("Alert", back_populates="corrective_actions")
    excursion = db.relationship("TemperatureExcursion", back_populates="corrective_actions")
    performed_by = db.relationship("User", back_populates="corrective_actions")

    def to_dict(self):
        return {
            "id": self.id,
            "alert_id": self.alert_id,
            "excursion_id": self.excursion_id,
            "performed_by_id": self.performed_by_id,
            "performed_by_name": self.performed_by.full_name if self.performed_by else None,
            "action_type": self.action_type,
            "notes": self.notes,
            "outcome": self.outcome,
            "performed_at": (
                self.performed_at.strftime("%Y-%m-%d %H:%M:%S") if self.performed_at else None
            ),
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# 14. Audit Logs
# ---------------------------------------------------------------------------
class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action = db.Column(db.String(60), nullable=False, index=True)
    entity_type = db.Column(db.String(60), nullable=False, index=True)
    entity_id = db.Column(db.Integer, nullable=True)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=current_ts, index=True)

    user = db.relationship("User", back_populates="audit_logs")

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
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# Legacy Key-Value Configuration Cache (Preserved for compatibility)
# ---------------------------------------------------------------------------
class HardwareConfig(db.Model):
    __tablename__ = "hardware_config"

    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(255), nullable=False)

    def to_dict(self):
        return {"key": self.key, "value": self.value}
