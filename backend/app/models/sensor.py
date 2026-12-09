"""Sensor devices and timestamped temperature/humidity readings."""

import enum
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow

if TYPE_CHECKING:  # pragma: no cover
    from app.models.container import Container
    from app.models.phc import PHC


class SensorSourceType(str, enum.Enum):
    SIMULATED = "SIMULATED"
    HARDWARE = "HARDWARE"


class SensorDevice(Base):
    __tablename__ = "sensor_devices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    phc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("phcs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    container_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("containers.id", ondelete="RESTRICT"), unique=True, nullable=False, index=True
    )
    device_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    source_type: Mapped[SensorSourceType] = mapped_column(
        SAEnum(SensorSourceType, name="sensor_source_type", native_enum=False, length=24, validate_strings=True),
        nullable=False,
        default=SensorSourceType.SIMULATED,
    )
    is_online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Device key: only the SHA-256 digest is stored. The prefix helps the lookup.
    api_key_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    api_key_prefix: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    api_key_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    firmware_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    phc: Mapped["PHC"] = relationship(lazy="joined")
    container: Mapped["Container"] = relationship(lazy="joined")


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    device_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sensor_devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("phcs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    container_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("containers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    humidity_pct: Mapped[float] = mapped_column(Float, nullable=False)
    door_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    power_on: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    battery_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    device: Mapped[SensorDevice] = relationship(lazy="joined")
