"""Vaccine batches and container-level inventory records."""

import enum
from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import Date, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow

if TYPE_CHECKING:  # pragma: no cover
    from app.models.container import Container
    from app.models.phc import PHC
    from app.models.user import User
    from app.models.vaccine import VaccineMaster


class ApprovalStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class VaccineBatch(Base):
    __tablename__ = "vaccine_batches"
    __table_args__ = (UniqueConstraint("vaccine_id", "batch_number", name="uq_vaccine_batch_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    vaccine_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vaccine_master.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_number: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    manufacturing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    doses_received: Mapped[int] = mapped_column(Integer, nullable=False)
    received_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    vaccine: Mapped["VaccineMaster"] = relationship(lazy="joined")

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<VaccineBatch {self.batch_number}>"


class ContainerVaccineRecord(Base):
    __tablename__ = "container_vaccine_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    phc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("phcs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    container_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("containers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("vaccine_batches.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity_doses: Mapped[int] = mapped_column(Integer, nullable=False)
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        SAEnum(ApprovalStatus, name="approval_status", native_enum=False, length=24, validate_strings=True),
        nullable=False,
        default=ApprovalStatus.PENDING,
        index=True,
    )
    submitted_by_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    reviewed_by_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    phc: Mapped["PHC"] = relationship(lazy="joined")
    container: Mapped["Container"] = relationship(lazy="joined")
    batch: Mapped[VaccineBatch] = relationship(lazy="joined")
    submitted_by: Mapped["User"] = relationship(foreign_keys=[submitted_by_id], lazy="joined")
    reviewed_by: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_id], lazy="joined")
