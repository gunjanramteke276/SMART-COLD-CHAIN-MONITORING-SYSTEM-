"""Alerts, risk assessments and precautionary actions for cold-chain safety."""

import enum
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow

if TYPE_CHECKING:  # pragma: no cover
    from app.models.container import Container
    from app.models.phc import PHC
    from app.models.user import User


class AlertType(str, enum.Enum):
    TEMPERATURE_HIGH = "TEMPERATURE_HIGH"
    TEMPERATURE_LOW = "TEMPERATURE_LOW"
    DOOR_OPEN = "DOOR_OPEN"
    POWER_LOSS = "POWER_LOSS"
    SENSOR_OFFLINE = "SENSOR_OFFLINE"


class AlertSeverity(str, enum.Enum):
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class AlertStatus(str, enum.Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"


class RiskLevel(str, enum.Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    phc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("phcs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    container_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("containers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    alert_type: Mapped[AlertType] = mapped_column(
        SAEnum(AlertType, name="alert_type", native_enum=False, length=32, validate_strings=True),
        nullable=False,
        index=True,
    )
    severity: Mapped[AlertSeverity] = mapped_column(
        SAEnum(AlertSeverity, name="alert_severity", native_enum=False, length=16, validate_strings=True),
        nullable=False,
        default=AlertSeverity.WARNING,
    )
    status: Mapped[AlertStatus] = mapped_column(
        SAEnum(AlertStatus, name="alert_status", native_enum=False, length=16, validate_strings=True),
        nullable=False,
        default=AlertStatus.OPEN,
        index=True,
    )
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    reading_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sensor_readings.id", ondelete="SET NULL"), nullable=True
    )
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    phc: Mapped["PHC"] = relationship(lazy="joined")
    container: Mapped["Container"] = relationship(lazy="joined")
    acknowledged_by: Mapped["User | None"] = relationship(lazy="joined")
    actions: Mapped[list["PrecautionaryAction"]] = relationship(
        back_populates="alert",
        cascade="all, delete-orphan",
        order_by="PrecautionaryAction.created_at",
    )


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    phc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("phcs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    container_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("containers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    level: Mapped[RiskLevel] = mapped_column(
        SAEnum(RiskLevel, name="risk_level", native_enum=False, length=16, validate_strings=True),
        nullable=False,
    )
    reasons: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    phc: Mapped["PHC"] = relationship(lazy="joined")
    container: Mapped["Container"] = relationship(lazy="joined")


class PrecautionaryAction(Base):
    __tablename__ = "precautionary_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    alert_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    action_code: Mapped[str] = mapped_column(String(48), nullable=False)
    instruction: Mapped[str] = mapped_column(String(500), nullable=False)
    is_done: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    done_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    alert: Mapped[Alert] = relationship(back_populates="actions")
    done_by: Mapped["User | None"] = relationship(lazy="joined")
