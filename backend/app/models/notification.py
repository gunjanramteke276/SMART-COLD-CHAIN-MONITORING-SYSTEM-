"""In-app notifications for alert escalation and daily digests."""

import enum
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow

if TYPE_CHECKING:  # pragma: no cover
    from app.models.alert import Alert
    from app.models.phc import PHC
    from app.models.user import User


class NotificationKind(str, enum.Enum):
    ALERT_OPENED = "ALERT_OPENED"
    ALERT_REMINDER = "ALERT_REMINDER"
    ALERT_ESCALATION = "ALERT_ESCALATION"
    DAILY_DIGEST = "DAILY_DIGEST"


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "dedupe_key", name="uq_notifications_user_dedupe"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    phc_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("phcs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    alert_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("alerts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    kind: Mapped[NotificationKind] = mapped_column(
        SAEnum(NotificationKind, name="notification_kind", native_enum=False, length=24, validate_strings=True),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(160), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user: Mapped["User"] = relationship(lazy="joined")
    phc: Mapped["PHC | None"] = relationship(lazy="joined")
    alert: Mapped["Alert | None"] = relationship(lazy="joined")
