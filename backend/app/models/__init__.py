"""Import every model so Alembic and create_all see the full schema."""

from app.models.alert import (
    Alert,
    AlertSeverity,
    AlertStatus,
    AlertType,
    PrecautionaryAction,
    RiskAssessment,
    RiskLevel,
)
from app.models.audit import AuditLog
from app.models.container import Container, ContainerStatus, ContainerType
from app.models.inventory import ApprovalStatus, ContainerVaccineRecord, VaccineBatch
from app.models.notification import Notification, NotificationKind
from app.models.phc import PHC
from app.models.prediction import MLPrediction
from app.models.sensor import SensorDevice, SensorReading, SensorSourceType
from app.models.token import RefreshToken
from app.models.user import Role, User, UserPHCAssignment
from app.models.vaccine import VaccineMaster, VaccineStorageRequirement

__all__ = [
    "Alert",
    "AlertSeverity",
    "AlertStatus",
    "AlertType",
    "ApprovalStatus",
    "AuditLog",
    "Container",
    "ContainerStatus",
    "ContainerType",
    "ContainerVaccineRecord",
    "MLPrediction",
    "Notification",
    "NotificationKind",
    "PHC",
    "PrecautionaryAction",
    "RefreshToken",
    "RiskAssessment",
    "RiskLevel",
    "Role",
    "SensorDevice",
    "SensorReading",
    "SensorSourceType",
    "User",
    "UserPHCAssignment",
    "VaccineBatch",
    "VaccineMaster",
    "VaccineStorageRequirement",
]
