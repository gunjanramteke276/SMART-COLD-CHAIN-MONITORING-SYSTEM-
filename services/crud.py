"""Spec-driven CRUD for the resource endpoints used by the web pages."""
from datetime import date

from database.models import (
    Device,
    Facility,
    Refrigerator,
    Vaccine,
    VaccineBatch,
    VaccineStorageRule,
)
from extensions import db
from services.errors import NotFoundError, ValidationError


def _text(value, field, max_length=None):
    if value is None:
        return None
    text = str(value).strip()
    if max_length and len(text) > max_length:
        raise ValidationError(f"Field '{field}' is longer than {max_length} characters.")
    return text or None


def _integer(value, field, minimum=None):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"Field '{field}' must be a whole number.")
    if minimum is not None and parsed < minimum:
        raise ValidationError(f"Field '{field}' must be at least {minimum}.")
    return parsed


def _decimal(value, field, minimum=None, maximum=None):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"Field '{field}' must be a number.")
    if minimum is not None and parsed < minimum:
        raise ValidationError(f"Field '{field}' must be at least {minimum}.")
    if maximum is not None and parsed > maximum:
        raise ValidationError(f"Field '{field}' must be at most {maximum}.")
    return parsed


def _boolean(value, field):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    raise ValidationError(f"Field '{field}' must be true or false.")


def _date(value, field):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ValidationError(f"Field '{field}' must be a date (YYYY-MM-DD).")


class BaseCrud:
    model = None
    fields: dict[str, object] = {}
    required: tuple[str, ...] = ()
    defaults: dict = {}

    # ---------------------------------------------------------------- helpers
    @classmethod
    def get(cls, item_id: int):
        item = db.session.get(cls.model, item_id)
        if not item:
            raise NotFoundError(f"{cls.model.__name__} #{item_id} not found.")
        return item

    @classmethod
    def list_all(cls):
        return cls.model.query.order_by(cls.model.id.asc()).all()

    @classmethod
    def _clean(cls, data: dict) -> dict:
        values = {}
        for key, value in data.items():
            if key not in cls.fields:
                continue
            caster = cls.fields[key]
            if value is None or (isinstance(value, str) and not value.strip()):
                values[key] = None
                continue
            values[key] = caster(value, key)
        return values

    @classmethod
    def _merged(cls, values: dict, item=None) -> dict:
        merged = {key: getattr(item, key) for key in cls.fields} if item else {}
        merged.update(values)
        return merged

    @classmethod
    def validate(cls, merged: dict, item=None):
        """Override for cross-field rules."""

    # ----------------------------------------------------------------- create
    @classmethod
    def create(cls, data: dict):
        values = cls._clean(data)
        for field in cls.required:
            if values.get(field) is None and field not in cls.defaults:
                raise ValidationError(f"Field '{field}' is required.")
        for field, value in cls.defaults.items():
            if values.get(field) is None:
                values[field] = value
        cls.validate(cls._merged(values), None)
        item = cls.model(**values)
        db.session.add(item)
        db.session.commit()
        return item

    # ----------------------------------------------------------------- update
    @classmethod
    def update(cls, item_id: int, data: dict):
        item = cls.get(item_id)
        values = cls._clean(data)
        cls.validate(cls._merged(values, item), item)
        for key, value in values.items():
            setattr(item, key, value)
        db.session.commit()
        return item

    @classmethod
    def delete(cls, item_id: int):
        item = cls.get(item_id)
        db.session.delete(item)
        db.session.commit()


class FacilityCrud(BaseCrud):
    model = Facility
    fields = {
        "code": lambda v, f: _text(v, f, 40),
        "name": lambda v, f: _text(v, f, 150),
        "facility_type": lambda v, f: _text(v, f, 60),
        "address": lambda v, f: _text(v, f, 255),
        "district": lambda v, f: _text(v, f, 100),
        "state": lambda v, f: _text(v, f, 100),
        "contact_phone": lambda v, f: _text(v, f, 30),
        "is_active": _boolean,
    }
    required = ("code", "name")
    defaults = {"facility_type": "Primary Health Centre", "is_active": True}


class DeviceCrud(BaseCrud):
    model = Device
    fields = {
        "device_uid": lambda v, f: _text(v, f, 64),
        "name": lambda v, f: _text(v, f, 150),
        "firmware_version": lambda v, f: _text(v, f, 60),
        "refrigerator_id": _integer,
        "bmp280_enabled": _boolean,
        "battery_enabled": _boolean,
        "is_active": _boolean,
    }
    required = ("device_uid", "name", "refrigerator_id")
    defaults = {"firmware_version": "v2.0.0-esp32", "bmp280_enabled": True,
                "battery_enabled": False, "is_active": True}


class RefrigeratorCrud(BaseCrud):
    model = Refrigerator
    fields = {
        "unit_code": lambda v, f: _text(v, f, 50),
        "name": lambda v, f: _text(v, f, 150),
        "model_type": lambda v, f: _text(v, f, 100),
        "facility_id": _integer,
        "target_min_temp": lambda v, f: _decimal(v, f, -50, 50),
        "target_max_temp": lambda v, f: _decimal(v, f, -50, 50),
        "capacity_liters": lambda v, f: _decimal(v, f, 0),
        "status": lambda v, f: _text(v, f, 40),
    }
    required = ("unit_code", "name", "facility_id")
    defaults = {
        "model_type": "Ice-Lined Refrigerator",
        "target_min_temp": 2.0,
        "target_max_temp": 8.0,
        "capacity_liters": 60.0,
        "status": "Active",
    }

    @classmethod
    def validate(cls, merged, item=None):
        if merged.get("target_min_temp") is None or merged.get("target_max_temp") is None:
            return
        if merged["target_min_temp"] >= merged["target_max_temp"]:
            raise ValidationError("Target minimum temperature must be below the target maximum.")


class VaccineCrud(BaseCrud):
    model = Vaccine
    fields = {
        "code": lambda v, f: _text(v, f, 40),
        "name": lambda v, f: _text(v, f, 150),
        "manufacturer": lambda v, f: _text(v, f, 150),
        "antigen_type": lambda v, f: _text(v, f, 80),
        "heat_sensitivity": lambda v, f: _text(v, f, 30),
        "freeze_sensitivity": _boolean,
        "description": lambda v, f: _text(v, f),
    }
    required = ("code", "name", "manufacturer")
    defaults = {"heat_sensitivity": "Moderate", "freeze_sensitivity": True}


class StorageRuleCrud(BaseCrud):
    model = VaccineStorageRule
    fields = {
        "vaccine_id": _integer,
        "min_temp_c": lambda v, f: _decimal(v, f, -50, 50),
        "max_temp_c": lambda v, f: _decimal(v, f, -50, 50),
        "critical_low_c": lambda v, f: _decimal(v, f, -50, 50),
        "critical_high_c": lambda v, f: _decimal(v, f, -50, 50),
        "max_excursion_minutes": lambda v, f: _integer(v, f, 1),
        "min_humidity_pct": lambda v, f: _decimal(v, f, 0, 100),
        "max_humidity_pct": lambda v, f: _decimal(v, f, 0, 100),
        "notes": lambda v, f: _text(v, f),
    }
    required = ("vaccine_id",)
    defaults = {
        "min_temp_c": 2.0,
        "max_temp_c": 8.0,
        "critical_low_c": 0.0,
        "critical_high_c": 10.0,
        "max_excursion_minutes": 30,
        "min_humidity_pct": 30.0,
        "max_humidity_pct": 75.0,
    }

    @classmethod
    def validate(cls, merged, item=None):
        if merged.get("min_temp_c") is None or merged.get("max_temp_c") is None:
            return
        if merged["min_temp_c"] >= merged["max_temp_c"]:
            raise ValidationError("Minimum storage temperature must be below the maximum.")


class VaccineBatchCrud(BaseCrud):
    model = VaccineBatch
    fields = {
        "batch_number": lambda v, f: _text(v, f, 80),
        "vaccine_id": _integer,
        "refrigerator_id": _integer,
        "doses_initial": lambda v, f: _integer(v, f, 0),
        "doses_remaining": lambda v, f: _integer(v, f, 0),
        "manufactured_date": _date,
        "expiry_date": _date,
        "status": lambda v, f: _text(v, f, 40),
    }
    required = ("batch_number", "vaccine_id", "refrigerator_id", "expiry_date")
    defaults = {"doses_initial": 0, "doses_remaining": 0, "status": "In Storage"}

    @classmethod
    def create(cls, data: dict):
        payload = dict(data)
        if payload.get("doses_remaining") in (None, ""):
            payload["doses_remaining"] = payload.get("doses_initial", 0)
        return super().create(payload)

    @classmethod
    def validate(cls, merged, item=None):
        initial = merged.get("doses_initial") or 0
        remaining = merged.get("doses_remaining") or 0
        if remaining > initial:
            raise ValidationError("Remaining doses cannot exceed the initial dose count.")
