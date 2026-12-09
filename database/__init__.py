"""Database package: model exports and startup helpers."""
from database.models import (  # noqa: F401
    Alert,
    AuditLog,
    Device,
    Facility,
    HardwareConfig,
    Refrigerator,
    Telemetry,
    TemperatureExcursion,
    User,
    Vaccine,
    VaccineBatch,
    VaccineStorageRule,
)
from extensions import db

__all__ = [
    "Alert",
    "AuditLog",
    "Device",
    "Facility",
    "HardwareConfig",
    "Refrigerator",
    "Telemetry",
    "TemperatureExcursion",
    "User",
    "Vaccine",
    "VaccineBatch",
    "VaccineStorageRule",
    "init_db",
]


def init_db():
    """Create missing tables and add the demo records."""
    from database.seed import seed_default_data

    db.create_all()
    seed_default_data()
