"""
CRUD Service Layer for all 14 Cold Chain Domain Entities.
Provides strict input validation, foreign-key existence checks, and AuditLog recording.
"""
from extensions import db
from database.models import (
    Facility,
    User,
    Refrigerator,
    Device,
    Sensor,
    Telemetry,
    Vaccine,
    VaccineStorageRule,
    VaccineBatch,
    TemperatureExcursion,
    RiskAssessment,
    CorrectiveAction,
    Alert,
    current_ts,
)
from services.validators import (
    ConflictError,
    NotFoundError,
    ValidationError,
    parse_bool,
    parse_date_str,
    parse_datetime_str,
    parse_float,
    parse_int,
    require_fields,
)
from services.audit_service import AuditService


def _get_or_404(model, record_id: int, label: str):
    obj = db.session.get(model, record_id)
    if not obj:
        raise NotFoundError(f"{label} #{record_id} not found.")
    return obj


# ---------------------------------------------------------------------------
# Facilities CRUD
# ---------------------------------------------------------------------------
class FacilityService:
    @staticmethod
    def list_all():
        return Facility.query.order_by(Facility.id.asc()).all()

    @staticmethod
    def get(facility_id: int) -> Facility:
        return _get_or_404(Facility, facility_id, "Facility")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> Facility:
        require_fields(data, ["code", "name"])
        code = str(data["code"]).strip()
        if Facility.query.filter_by(code=code).first():
            raise ConflictError(f"Facility code '{code}' already exists.")
        fac = Facility(
            code=code,
            name=str(data["name"]).strip(),
            facility_type=str(data.get("facility_type", "Primary Health Centre")).strip(),
            address=data.get("address"),
            district=data.get("district"),
            state=data.get("state"),
            contact_phone=data.get("contact_phone"),
            is_active=parse_bool(data.get("is_active"), True),
        )
        db.session.add(fac)
        db.session.flush()
        AuditService.log("CREATE", "Facility", fac.id, actor_id, f"Created facility {fac.code}", commit=False)
        db.session.commit()
        return fac

    @staticmethod
    def update(facility_id: int, data: dict, actor_id: int | None = None) -> Facility:
        fac = FacilityService.get(facility_id)
        if "code" in data and str(data["code"]).strip() != fac.code:
            new_code = str(data["code"]).strip()
            if Facility.query.filter_by(code=new_code).first():
                raise ConflictError(f"Facility code '{new_code}' already exists.")
            fac.code = new_code
        for attr in ("name", "facility_type", "address", "district", "state", "contact_phone"):
            if attr in data and data[attr] is not None:
                setattr(fac, attr, str(data[attr]).strip())
        if "is_active" in data:
            fac.is_active = parse_bool(data["is_active"], fac.is_active)
        AuditService.log("UPDATE", "Facility", fac.id, actor_id, f"Updated facility {fac.code}", commit=False)
        db.session.commit()
        return fac

    @staticmethod
    def delete(facility_id: int, actor_id: int | None = None):
        fac = FacilityService.get(facility_id)
        code = fac.code
        db.session.delete(fac)
        AuditService.log("DELETE", "Facility", facility_id, actor_id, f"Deleted facility {code}", commit=False)
        db.session.commit()


# ---------------------------------------------------------------------------
# Users CRUD
# ---------------------------------------------------------------------------
class UserService:
    @staticmethod
    def list_all():
        return User.query.order_by(User.id.asc()).all()

    @staticmethod
    def get(user_id: int) -> User:
        return _get_or_404(User, user_id, "User")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> User:
        require_fields(data, ["username", "email", "password", "full_name", "role"])
        username = str(data["username"]).strip()
        email = str(data["email"]).strip().lower()
        if User.query.filter_by(username=username).first():
            raise ConflictError(f"Username '{username}' already exists.")
        if User.query.filter_by(email=email).first():
            raise ConflictError(f"Email '{email}' already exists.")

        fac_id = data.get("facility_id")
        fac_name = str(data.get("facility", "Primary Health Centre")).strip()
        if fac_id is not None:
            fac = FacilityService.get(parse_int(fac_id, "facility_id", 1))
            fac_id = fac.id
            fac_name = fac.name

        user = User(
            username=username,
            email=email,
            full_name=str(data["full_name"]).strip(),
            role=str(data["role"]).strip(),
            facility_id=fac_id,
            facility_name=fac_name,
            is_active=parse_bool(data.get("is_active"), True),
        )
        user.set_password(str(data["password"]))
        db.session.add(user)
        db.session.flush()
        AuditService.log("CREATE", "User", user.id, actor_id, f"Created user {user.username}", commit=False)
        db.session.commit()
        return user

    @staticmethod
    def update(user_id: int, data: dict, actor_id: int | None = None) -> User:
        user = UserService.get(user_id)
        if "email" in data and str(data["email"]).strip().lower() != user.email:
            new_email = str(data["email"]).strip().lower()
            if User.query.filter_by(email=new_email).first():
                raise ConflictError(f"Email '{new_email}' already exists.")
            user.email = new_email
        for attr in ("full_name", "role"):
            if attr in data and data[attr] is not None:
                setattr(user, attr, str(data[attr]).strip())
        if "facility_id" in data:
            if data["facility_id"] is None:
                user.facility_id = None
            else:
                fac = FacilityService.get(parse_int(data["facility_id"], "facility_id", 1))
                user.facility_id = fac.id
                user.facility_name = fac.name
        if "password" in data and data["password"]:
            user.set_password(str(data["password"]))
        if "is_active" in data:
            user.is_active = parse_bool(data["is_active"], user.is_active)

        AuditService.log("UPDATE", "User", user.id, actor_id, f"Updated user {user.username}", commit=False)
        db.session.commit()
        return user

    @staticmethod
    def delete(user_id: int, actor_id: int | None = None):
        user = UserService.get(user_id)
        uname = user.username
        db.session.delete(user)
        AuditService.log("DELETE", "User", user_id, actor_id, f"Deleted user {uname}", commit=False)
        db.session.commit()


# ---------------------------------------------------------------------------
# Refrigerators CRUD
# ---------------------------------------------------------------------------
class RefrigeratorService:
    @staticmethod
    def list_all():
        return Refrigerator.query.order_by(Refrigerator.id.asc()).all()

    @staticmethod
    def get(refrig_id: int) -> Refrigerator:
        return _get_or_404(Refrigerator, refrig_id, "Refrigerator")

    @staticmethod
    def get_details(refrig_id: int) -> dict:
        refrig = RefrigeratorService.get(refrig_id)
        latest_tel = (
            Telemetry.query.filter_by(refrigerator_id=refrig.id)
            .order_by(Telemetry.recorded_at.desc(), Telemetry.id.desc())
            .first()
        )
        batches = refrig.vaccine_batches.order_by(
            VaccineBatch.expiry_date.asc(), VaccineBatch.id.asc()
        ).all()
        active_alerts = (
            refrig.alerts.filter_by(resolved=False)
            .order_by(Alert.triggered_at.desc(), Alert.id.desc())
            .limit(10)
            .all()
        )
        return {
            "refrigerator": refrig.to_dict(),
            "devices": [device.to_dict() for device in refrig.devices.order_by(Device.id.asc()).all()],
            "latest_telemetry": latest_tel.to_dict() if latest_tel else None,
            "vaccine_batches": [batch.to_dict() for batch in batches],
            "active_alerts": [alert.to_dict() for alert in active_alerts],
            "open_excursions_count": refrig.temperature_excursions.filter_by(status="Open").count(),
        }

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> Refrigerator:
        require_fields(data, ["unit_code", "name", "facility_id"])
        unit_code = str(data["unit_code"]).strip()
        if Refrigerator.query.filter_by(unit_code=unit_code).first():
            raise ConflictError(f"Refrigerator unit_code '{unit_code}' already exists.")
        fac = FacilityService.get(parse_int(data["facility_id"], "facility_id", 1))

        min_t = parse_float(data.get("target_min_temp", 2.0), "target_min_temp", -40.0, 25.0)
        max_t = parse_float(data.get("target_max_temp", 8.0), "target_max_temp", -40.0, 30.0)
        if min_t >= max_t:
            raise ValidationError("target_min_temp must be less than target_max_temp.")

        refrig = Refrigerator(
            unit_code=unit_code,
            name=str(data["name"]).strip(),
            model_type=str(data.get("model_type", "Ice-Lined Refrigerator")).strip(),
            facility_id=fac.id,
            target_min_temp=min_t,
            target_max_temp=max_t,
            capacity_liters=parse_float(data.get("capacity_liters", 60.0), "capacity_liters", 1.0),
            status=str(data.get("status", "Active")).strip(),
        )
        db.session.add(refrig)
        db.session.flush()
        AuditService.log("CREATE", "Refrigerator", refrig.id, actor_id, f"Created refrigerator {unit_code}", commit=False)
        db.session.commit()
        return refrig

    @staticmethod
    def update(refrig_id: int, data: dict, actor_id: int | None = None) -> Refrigerator:
        refrig = RefrigeratorService.get(refrig_id)
        if "unit_code" in data and data["unit_code"] is not None:
            new_code = str(data["unit_code"]).strip()
            if not new_code:
                raise ValidationError("unit_code cannot be empty.")
            if new_code != refrig.unit_code:
                if Refrigerator.query.filter_by(unit_code=new_code).first():
                    raise ConflictError(f"Refrigerator unit_code '{new_code}' already exists.")
                refrig.unit_code = new_code
        if "facility_id" in data:
            fac = FacilityService.get(parse_int(data["facility_id"], "facility_id", 1))
            refrig.facility_id = fac.id
        for attr in ("name", "model_type", "status"):
            if attr in data and data[attr] is not None:
                setattr(refrig, attr, str(data[attr]).strip())
        if "target_min_temp" in data:
            refrig.target_min_temp = parse_float(data["target_min_temp"], "target_min_temp", -40.0, 25.0)
        if "target_max_temp" in data:
            refrig.target_max_temp = parse_float(data["target_max_temp"], "target_max_temp", -40.0, 30.0)
        if refrig.target_min_temp >= refrig.target_max_temp:
            raise ValidationError("target_min_temp must be less than target_max_temp.")
        if "capacity_liters" in data and data["capacity_liters"] is not None:
            refrig.capacity_liters = parse_float(data["capacity_liters"], "capacity_liters", 1.0)
        AuditService.log("UPDATE", "Refrigerator", refrig.id, actor_id, f"Updated refrigerator {refrig.unit_code}", commit=False)
        db.session.commit()
        return refrig

    @staticmethod
    def delete(refrig_id: int, actor_id: int | None = None):
        refrig = RefrigeratorService.get(refrig_id)
        code = refrig.unit_code
        db.session.delete(refrig)
        AuditService.log("DELETE", "Refrigerator", refrig_id, actor_id, f"Deleted refrigerator {code}", commit=False)
        db.session.commit()


# ---------------------------------------------------------------------------
# Devices & Sensors CRUD
# ---------------------------------------------------------------------------
class DeviceService:
    @staticmethod
    def list_all():
        return Device.query.order_by(Device.id.asc()).all()

    @staticmethod
    def get(device_id: int) -> Device:
        return _get_or_404(Device, device_id, "Device")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> Device:
        require_fields(data, ["device_uid", "name", "refrigerator_id"])
        uid = str(data["device_uid"]).strip()
        if Device.query.filter_by(device_uid=uid).first():
            raise ConflictError(f"Device UID '{uid}' already exists.")
        refrig = RefrigeratorService.get(parse_int(data["refrigerator_id"], "refrigerator_id", 1))
        dev = Device(
            device_uid=uid,
            name=str(data["name"]).strip(),
            firmware_version=str(data.get("firmware_version", "v1.4.0-esp32-core")).strip(),
            refrigerator_id=refrig.id,
            bmp280_enabled=parse_bool(data.get("bmp280_enabled"), True),
            battery_enabled=False,
            is_active=parse_bool(data.get("is_active"), True),
        )
        db.session.add(dev)
        db.session.flush()
        AuditService.log("CREATE", "Device", dev.id, actor_id, f"Created device {uid}", commit=False)
        db.session.commit()
        return dev

    @staticmethod
    def update(device_id: int, data: dict, actor_id: int | None = None) -> Device:
        dev = DeviceService.get(device_id)
        if "refrigerator_id" in data:
            refrig = RefrigeratorService.get(parse_int(data["refrigerator_id"], "refrigerator_id", 1))
            dev.refrigerator_id = refrig.id
        for attr in ("name", "firmware_version"):
            if attr in data and data[attr] is not None:
                setattr(dev, attr, str(data[attr]).strip())
        if "bmp280_enabled" in data:
            dev.bmp280_enabled = parse_bool(data["bmp280_enabled"], dev.bmp280_enabled)
        if "is_active" in data:
            dev.is_active = parse_bool(data["is_active"], dev.is_active)
        AuditService.log("UPDATE", "Device", dev.id, actor_id, f"Updated device {dev.device_uid}", commit=False)
        db.session.commit()
        return dev

    @staticmethod
    def delete(device_id: int, actor_id: int | None = None):
        dev = DeviceService.get(device_id)
        uid = dev.device_uid
        db.session.delete(dev)
        AuditService.log("DELETE", "Device", device_id, actor_id, f"Deleted device {uid}", commit=False)
        db.session.commit()


class SensorService:
    @staticmethod
    def list_all(device_id: int | None = None):
        query = Sensor.query
        if device_id is not None:
            query = query.filter_by(device_id=device_id)
        return query.order_by(Sensor.id.asc()).all()

    @staticmethod
    def get(sensor_id: int) -> Sensor:
        return _get_or_404(Sensor, sensor_id, "Sensor")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> Sensor:
        require_fields(data, ["device_id", "sensor_code", "sensor_type", "hardware_model", "interface_bus", "unit"])
        code = str(data["sensor_code"]).strip()
        if Sensor.query.filter_by(sensor_code=code).first():
            raise ConflictError(f"Sensor code '{code}' already exists.")
        dev = DeviceService.get(parse_int(data["device_id"], "device_id", 1))
        sensor = Sensor(
            device_id=dev.id,
            sensor_code=code,
            sensor_type=str(data["sensor_type"]).strip().upper(),
            hardware_model=str(data["hardware_model"]).strip(),
            interface_bus=str(data["interface_bus"]).strip(),
            unit=str(data["unit"]).strip(),
            is_enabled=parse_bool(data.get("is_enabled"), True),
            calibration_offset=parse_float(data.get("calibration_offset", 0.0), "calibration_offset", -10.0, 10.0),
            status=str(data.get("status", "Active")).strip(),
        )
        db.session.add(sensor)
        db.session.flush()
        AuditService.log("CREATE", "Sensor", sensor.id, actor_id, f"Created sensor {code}", commit=False)
        db.session.commit()
        return sensor

    @staticmethod
    def update(sensor_id: int, data: dict, actor_id: int | None = None) -> Sensor:
        sensor = SensorService.get(sensor_id)
        for attr in ("hardware_model", "interface_bus", "unit", "status"):
            if attr in data and data[attr] is not None:
                setattr(sensor, attr, str(data[attr]).strip())
        if "is_enabled" in data:
            sensor.is_enabled = parse_bool(data["is_enabled"], sensor.is_enabled)
        if "calibration_offset" in data:
            sensor.calibration_offset = parse_float(data["calibration_offset"], "calibration_offset", -10.0, 10.0)
        AuditService.log("UPDATE", "Sensor", sensor.id, actor_id, f"Updated sensor {sensor.sensor_code}", commit=False)
        db.session.commit()
        return sensor

    @staticmethod
    def delete(sensor_id: int, actor_id: int | None = None):
        sensor = SensorService.get(sensor_id)
        code = sensor.sensor_code
        db.session.delete(sensor)
        AuditService.log("DELETE", "Sensor", sensor_id, actor_id, f"Deleted sensor {code}", commit=False)
        db.session.commit()


# ---------------------------------------------------------------------------
# Vaccines, Storage Rules, and Vaccine Batches CRUD
# ---------------------------------------------------------------------------
class VaccineService:
    @staticmethod
    def list_all():
        return Vaccine.query.order_by(Vaccine.id.asc()).all()

    @staticmethod
    def get(vaccine_id: int) -> Vaccine:
        return _get_or_404(Vaccine, vaccine_id, "Vaccine")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> Vaccine:
        require_fields(data, ["code", "name", "manufacturer"])
        code = str(data["code"]).strip()
        if Vaccine.query.filter_by(code=code).first():
            raise ConflictError(f"Vaccine code '{code}' already exists.")
        vac = Vaccine(
            code=code,
            name=str(data["name"]).strip(),
            manufacturer=str(data["manufacturer"]).strip(),
            antigen_type=data.get("antigen_type"),
            heat_sensitivity=str(data.get("heat_sensitivity", "Moderate")).strip(),
            freeze_sensitivity=parse_bool(data.get("freeze_sensitivity"), True),
            description=data.get("description"),
        )
        db.session.add(vac)
        db.session.flush()
        AuditService.log("CREATE", "Vaccine", vac.id, actor_id, f"Created vaccine {code}", commit=False)
        db.session.commit()
        return vac

    @staticmethod
    def update(vaccine_id: int, data: dict, actor_id: int | None = None) -> Vaccine:
        vac = VaccineService.get(vaccine_id)
        for attr in ("name", "manufacturer", "antigen_type", "heat_sensitivity", "description"):
            if attr in data and data[attr] is not None:
                setattr(vac, attr, str(data[attr]).strip())
        if "freeze_sensitivity" in data:
            vac.freeze_sensitivity = parse_bool(data["freeze_sensitivity"], vac.freeze_sensitivity)
        AuditService.log("UPDATE", "Vaccine", vac.id, actor_id, f"Updated vaccine {vac.code}", commit=False)
        db.session.commit()
        return vac

    @staticmethod
    def delete(vaccine_id: int, actor_id: int | None = None):
        vac = VaccineService.get(vaccine_id)
        code = vac.code
        db.session.delete(vac)
        AuditService.log("DELETE", "Vaccine", vaccine_id, actor_id, f"Deleted vaccine {code}", commit=False)
        db.session.commit()


class StorageRuleService:
    @staticmethod
    def list_all(vaccine_id: int | None = None):
        query = VaccineStorageRule.query
        if vaccine_id is not None:
            query = query.filter_by(vaccine_id=vaccine_id)
        return query.order_by(VaccineStorageRule.id.asc()).all()

    @staticmethod
    def get(rule_id: int) -> VaccineStorageRule:
        return _get_or_404(VaccineStorageRule, rule_id, "VaccineStorageRule")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> VaccineStorageRule:
        require_fields(data, ["vaccine_id"])
        vac = VaccineService.get(parse_int(data["vaccine_id"], "vaccine_id", 1))
        min_c = parse_float(data.get("min_temp_c", 2.0), "min_temp_c", -70.0, 25.0)
        max_c = parse_float(data.get("max_temp_c", 8.0), "max_temp_c", -70.0, 30.0)
        if min_c >= max_c:
            raise ValidationError("min_temp_c must be less than max_temp_c.")

        rule = VaccineStorageRule(
            vaccine_id=vac.id,
            min_temp_c=min_c,
            max_temp_c=max_c,
            critical_low_c=parse_float(data.get("critical_low_c", 0.0), "critical_low_c", -80.0, 25.0),
            critical_high_c=parse_float(data.get("critical_high_c", 10.0), "critical_high_c", -60.0, 40.0),
            max_excursion_minutes=parse_int(data.get("max_excursion_minutes", 30), "max_excursion_minutes", 1),
            min_humidity_pct=parse_float(data.get("min_humidity_pct", 30.0), "min_humidity_pct", 0.0, 100.0),
            max_humidity_pct=parse_float(data.get("max_humidity_pct", 75.0), "max_humidity_pct", 0.0, 100.0),
            notes=data.get("notes"),
        )
        db.session.add(rule)
        db.session.flush()
        AuditService.log("CREATE", "VaccineStorageRule", rule.id, actor_id, f"Created rule for vaccine #{vac.id}", commit=False)
        db.session.commit()
        return rule

    @staticmethod
    def update(rule_id: int, data: dict, actor_id: int | None = None) -> VaccineStorageRule:
        rule = StorageRuleService.get(rule_id)
        for attr in ("min_temp_c", "max_temp_c", "critical_low_c", "critical_high_c", "min_humidity_pct", "max_humidity_pct"):
            if attr in data and data[attr] is not None:
                setattr(rule, attr, parse_float(data[attr], attr, -80.0, 100.0))
        if rule.min_temp_c >= rule.max_temp_c:
            raise ValidationError("min_temp_c must be less than max_temp_c.")
        if "max_excursion_minutes" in data and data["max_excursion_minutes"] is not None:
            rule.max_excursion_minutes = parse_int(data["max_excursion_minutes"], "max_excursion_minutes", 1)
        if "notes" in data:
            rule.notes = data["notes"]
        AuditService.log("UPDATE", "VaccineStorageRule", rule.id, actor_id, f"Updated storage rule #{rule.id}", commit=False)
        db.session.commit()
        return rule

    @staticmethod
    def delete(rule_id: int, actor_id: int | None = None):
        rule = StorageRuleService.get(rule_id)
        db.session.delete(rule)
        AuditService.log("DELETE", "VaccineStorageRule", rule_id, actor_id, f"Deleted storage rule #{rule_id}", commit=False)
        db.session.commit()


class VaccineBatchService:
    @staticmethod
    def list_all(refrigerator_id: int | None = None):
        query = VaccineBatch.query
        if refrigerator_id is not None:
            query = query.filter_by(refrigerator_id=refrigerator_id)
        return query.order_by(VaccineBatch.id.asc()).all()

    @staticmethod
    def get(batch_id: int) -> VaccineBatch:
        return _get_or_404(VaccineBatch, batch_id, "VaccineBatch")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> VaccineBatch:
        require_fields(data, ["batch_number", "vaccine_id", "refrigerator_id", "doses_initial", "expiry_date"])
        bnum = str(data["batch_number"]).strip()
        if VaccineBatch.query.filter_by(batch_number=bnum).first():
            raise ConflictError(f"Batch number '{bnum}' already exists.")
        vac = VaccineService.get(parse_int(data["vaccine_id"], "vaccine_id", 1))
        refrig = RefrigeratorService.get(parse_int(data["refrigerator_id"], "refrigerator_id", 1))
        d_init = parse_int(data["doses_initial"], "doses_initial", 1)
        d_rem = parse_int(data.get("doses_remaining", d_init), "doses_remaining", 0, d_init)
        exp_date = parse_date_str(data["expiry_date"], "expiry_date")
        mfg_date = parse_date_str(data["manufactured_date"], "manufactured_date") if data.get("manufactured_date") else None

        batch = VaccineBatch(
            batch_number=bnum,
            vaccine_id=vac.id,
            refrigerator_id=refrig.id,
            doses_initial=d_init,
            doses_remaining=d_rem,
            manufactured_date=mfg_date,
            expiry_date=exp_date,
            status=str(data.get("status", "In Storage")).strip(),
        )
        db.session.add(batch)
        db.session.flush()
        AuditService.log("CREATE", "VaccineBatch", batch.id, actor_id, f"Created batch {bnum}", commit=False)
        db.session.commit()
        return batch

    @staticmethod
    def update(batch_id: int, data: dict, actor_id: int | None = None) -> VaccineBatch:
        batch = VaccineBatchService.get(batch_id)
        if "refrigerator_id" in data:
            refrig = RefrigeratorService.get(parse_int(data["refrigerator_id"], "refrigerator_id", 1))
            batch.refrigerator_id = refrig.id
        if "doses_remaining" in data:
            batch.doses_remaining = parse_int(data["doses_remaining"], "doses_remaining", 0, batch.doses_initial)
        if "expiry_date" in data:
            batch.expiry_date = parse_date_str(data["expiry_date"], "expiry_date")
        if "status" in data and data["status"] is not None:
            batch.status = str(data["status"]).strip()
        AuditService.log("UPDATE", "VaccineBatch", batch.id, actor_id, f"Updated batch {batch.batch_number}", commit=False)
        db.session.commit()
        return batch

    @staticmethod
    def delete(batch_id: int, actor_id: int | None = None):
        batch = VaccineBatchService.get(batch_id)
        bnum = batch.batch_number
        db.session.delete(batch)
        AuditService.log("DELETE", "VaccineBatch", batch_id, actor_id, f"Deleted batch {bnum}", commit=False)
        db.session.commit()


# ---------------------------------------------------------------------------
# Temperature Excursions, Risk Assessments & Corrective Actions CRUD
# ---------------------------------------------------------------------------
class ExcursionService:
    @staticmethod
    def list_all(status: str | None = None, limit: int = 100):
        query = TemperatureExcursion.query
        if status:
            query = query.filter_by(status=status)
        return query.order_by(TemperatureExcursion.id.desc()).limit(limit).all()

    @staticmethod
    def get(excursion_id: int) -> TemperatureExcursion:
        return _get_or_404(TemperatureExcursion, excursion_id, "TemperatureExcursion")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> TemperatureExcursion:
        require_fields(data, ["refrigerator_id", "device_id", "excursion_type"])
        refrig = RefrigeratorService.get(parse_int(data["refrigerator_id"], "refrigerator_id", 1))
        dev = DeviceService.get(parse_int(data["device_id"], "device_id", 1))
        exc_type = str(data["excursion_type"]).strip().upper()
        if exc_type not in ("HIGH_TEMP", "LOW_TEMP"):
            raise ValidationError("excursion_type must be 'HIGH_TEMP' or 'LOW_TEMP'.")
        started = parse_datetime_str(data["started_at"], "started_at") if data.get("started_at") else current_ts()
        exc = TemperatureExcursion(
            refrigerator_id=refrig.id,
            device_id=dev.id,
            excursion_type=exc_type,
            severity=str(data.get("severity", "Critical")).strip(),
            started_at=started,
            duration_minutes=parse_float(data.get("duration_minutes", 0.0), "duration_minutes", 0.0),
            peak_temp=parse_float(data["peak_temp"], "peak_temp") if data.get("peak_temp") is not None else None,
            min_temp=parse_float(data["min_temp"], "min_temp") if data.get("min_temp") is not None else None,
            status=str(data.get("status", "Open")).strip(),
        )
        db.session.add(exc)
        db.session.flush()
        AuditService.log("CREATE", "TemperatureExcursion", exc.id, actor_id, f"Created excursion {exc_type}", commit=False)
        db.session.commit()
        return exc

    @staticmethod
    def update(excursion_id: int, data: dict, actor_id: int | None = None) -> TemperatureExcursion:
        exc = ExcursionService.get(excursion_id)
        if "status" in data and data["status"] is not None:
            exc.status = str(data["status"]).strip()
            if exc.status == "Closed" and not exc.ended_at:
                exc.ended_at = current_ts()
        if "duration_minutes" in data and data["duration_minutes"] is not None:
            exc.duration_minutes = parse_float(data["duration_minutes"], "duration_minutes", 0.0)
        AuditService.log("UPDATE", "TemperatureExcursion", exc.id, actor_id, f"Updated excursion #{exc.id}", commit=False)
        db.session.commit()
        return exc

    @staticmethod
    def delete(excursion_id: int, actor_id: int | None = None):
        exc = ExcursionService.get(excursion_id)
        db.session.delete(exc)
        AuditService.log("DELETE", "TemperatureExcursion", excursion_id, actor_id, f"Deleted excursion #{excursion_id}", commit=False)
        db.session.commit()


class RiskAssessmentService:
    VALID_LEVELS = {"Low", "Moderate", "High", "Critical"}

    @staticmethod
    def list_all(limit: int = 100):
        return RiskAssessment.query.order_by(RiskAssessment.id.desc()).limit(limit).all()

    @staticmethod
    def get(assessment_id: int) -> RiskAssessment:
        return _get_or_404(RiskAssessment, assessment_id, "RiskAssessment")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> RiskAssessment:
        require_fields(data, ["refrigerator_id", "risk_level", "summary"])
        refrig = RefrigeratorService.get(parse_int(data["refrigerator_id"], "refrigerator_id", 1))
        level = str(data["risk_level"]).strip().capitalize()
        if level not in RiskAssessmentService.VALID_LEVELS:
            raise ValidationError(f"risk_level must be one of {sorted(RiskAssessmentService.VALID_LEVELS)}.")

        batch_id = None
        if data.get("vaccine_batch_id") is not None:
            batch = VaccineBatchService.get(parse_int(data["vaccine_batch_id"], "vaccine_batch_id", 1))
            batch_id = batch.id

        excursion_id = None
        if data.get("excursion_id") is not None:
            exc = ExcursionService.get(parse_int(data["excursion_id"], "excursion_id", 1))
            excursion_id = exc.id

        assessment = RiskAssessment(
            refrigerator_id=refrig.id,
            vaccine_batch_id=batch_id,
            excursion_id=excursion_id,
            assessed_by_id=actor_id,
            risk_level=level,
            risk_score=parse_float(data.get("risk_score", 0.0), "risk_score", 0.0, 100.0),
            assessment_method=str(data.get("assessment_method", "MANUAL_REVIEW")).strip(),
            summary=str(data["summary"]).strip(),
            recommendation=data.get("recommendation"),
            assessed_at=current_ts(),
        )
        db.session.add(assessment)
        db.session.flush()
        AuditService.log("CREATE", "RiskAssessment", assessment.id, actor_id, f"Recorded {level} risk assessment", commit=False)
        db.session.commit()
        return assessment

    @staticmethod
    def update(assessment_id: int, data: dict, actor_id: int | None = None) -> RiskAssessment:
        ra = RiskAssessmentService.get(assessment_id)
        if "risk_level" in data and data["risk_level"] is not None:
            level = str(data["risk_level"]).strip().capitalize()
            if level not in RiskAssessmentService.VALID_LEVELS:
                raise ValidationError(f"risk_level must be one of {sorted(RiskAssessmentService.VALID_LEVELS)}.")
            ra.risk_level = level
        if "risk_score" in data and data["risk_score"] is not None:
            ra.risk_score = parse_float(data["risk_score"], "risk_score", 0.0, 100.0)
        for attr in ("summary", "recommendation", "assessment_method"):
            if attr in data and data[attr] is not None:
                setattr(ra, attr, str(data[attr]).strip())
        AuditService.log("UPDATE", "RiskAssessment", ra.id, actor_id, f"Updated risk assessment #{ra.id}", commit=False)
        db.session.commit()
        return ra

    @staticmethod
    def delete(assessment_id: int, actor_id: int | None = None):
        ra = RiskAssessmentService.get(assessment_id)
        db.session.delete(ra)
        AuditService.log("DELETE", "RiskAssessment", assessment_id, actor_id, f"Deleted risk assessment #{assessment_id}", commit=False)
        db.session.commit()


class CorrectiveActionService:
    @staticmethod
    def list_all(limit: int = 100):
        return CorrectiveAction.query.order_by(CorrectiveAction.id.desc()).limit(limit).all()

    @staticmethod
    def get(action_id: int) -> CorrectiveAction:
        return _get_or_404(CorrectiveAction, action_id, "CorrectiveAction")

    @staticmethod
    def create(data: dict, actor_id: int | None = None) -> CorrectiveAction:
        require_fields(data, ["action_type", "notes"])
        performer_id = data.get("performed_by_id") or actor_id
        if not performer_id:
            raise ValidationError("performed_by_id is required.")
        performer = UserService.get(parse_int(performer_id, "performed_by_id", 1))

        alert_id = None
        if data.get("alert_id") is not None:
            alert = _get_or_404(Alert, parse_int(data["alert_id"], "alert_id", 1), "Alert")
            alert_id = alert.id

        excursion_id = None
        if data.get("excursion_id") is not None:
            exc = ExcursionService.get(parse_int(data["excursion_id"], "excursion_id", 1))
            excursion_id = exc.id

        ca = CorrectiveAction(
            alert_id=alert_id,
            excursion_id=excursion_id,
            performed_by_id=performer.id,
            action_type=str(data["action_type"]).strip().upper(),
            notes=str(data["notes"]).strip(),
            outcome=str(data.get("outcome", "Pending")).strip(),
            performed_at=current_ts(),
        )
        db.session.add(ca)
        db.session.flush()
        AuditService.log("CREATE", "CorrectiveAction", ca.id, actor_id or performer.id, f"Logged corrective action {ca.action_type}", commit=False)
        db.session.commit()
        return ca

    @staticmethod
    def update(action_id: int, data: dict, actor_id: int | None = None) -> CorrectiveAction:
        ca = CorrectiveActionService.get(action_id)
        for attr in ("action_type", "notes", "outcome"):
            if attr in data and data[attr] is not None:
                setattr(ca, attr, str(data[attr]).strip())
        AuditService.log("UPDATE", "CorrectiveAction", ca.id, actor_id, f"Updated corrective action #{ca.id}", commit=False)
        db.session.commit()
        return ca

    @staticmethod
    def delete(action_id: int, actor_id: int | None = None):
        ca = CorrectiveActionService.get(action_id)
        db.session.delete(ca)
        AuditService.log("DELETE", "CorrectiveAction", action_id, actor_id, f"Deleted corrective action #{action_id}", commit=False)
        db.session.commit()


class TelemetryCrudService:
    @staticmethod
    def list_all(device_id: int | None = None, limit: int = 100):
        query = Telemetry.query
        if device_id is not None:
            query = query.filter_by(device_id=device_id)
        return query.order_by(Telemetry.id.desc()).limit(limit).all()

    @staticmethod
    def get(telemetry_id: int) -> Telemetry:
        return _get_or_404(Telemetry, telemetry_id, "Telemetry")

    @staticmethod
    def delete(telemetry_id: int, actor_id: int | None = None):
        row = TelemetryCrudService.get(telemetry_id)
        db.session.delete(row)
        AuditService.log("DELETE", "Telemetry", telemetry_id, actor_id, f"Deleted telemetry #{telemetry_id}", commit=False)
        db.session.commit()
