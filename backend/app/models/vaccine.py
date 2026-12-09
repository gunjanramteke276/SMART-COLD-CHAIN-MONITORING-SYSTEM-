"""Vaccine master catalogue and storage temperature/humidity requirements."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow


class VaccineMaster(Base):
    __tablename__ = "vaccine_master"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    manufacturer: Mapped[str | None] = mapped_column(String(150), nullable=True)
    doses_per_vial: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    is_freeze_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_heat_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    storage_requirement: Mapped["VaccineStorageRequirement | None"] = relationship(
        back_populates="vaccine",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="joined",
    )

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<VaccineMaster {self.code}>"


class VaccineStorageRequirement(Base):
    __tablename__ = "vaccine_storage_requirements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    vaccine_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vaccine_master.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    min_temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    max_temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    ideal_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    vaccine: Mapped[VaccineMaster] = relationship(back_populates="storage_requirement")
