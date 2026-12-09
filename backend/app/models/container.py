"""Cold-chain vaccine storage containers."""

import enum
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import DateTime, Enum as SAEnum, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow

if TYPE_CHECKING:  # pragma: no cover
    from app.models.phc import PHC


class ContainerType(str, enum.Enum):
    ILR = "ILR"
    DEEP_FREEZER = "DEEP_FREEZER"
    COLD_BOX = "COLD_BOX"
    VACCINE_CARRIER = "VACCINE_CARRIER"


class ContainerStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    MAINTENANCE = "MAINTENANCE"
    OFFLINE = "OFFLINE"
    DECOMMISSIONED = "DECOMMISSIONED"


class Container(Base):
    __tablename__ = "containers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    phc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("phcs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    container_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    container_type: Mapped[ContainerType] = mapped_column(
        SAEnum(ContainerType, name="container_type", native_enum=False, length=32, validate_strings=True),
        nullable=False,
    )
    capacity_liters: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[ContainerStatus] = mapped_column(
        SAEnum(ContainerStatus, name="container_status", native_enum=False, length=32, validate_strings=True),
        nullable=False,
        default=ContainerStatus.ACTIVE,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    phc: Mapped["PHC"] = relationship(lazy="joined")

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<Container {self.container_code}>"
