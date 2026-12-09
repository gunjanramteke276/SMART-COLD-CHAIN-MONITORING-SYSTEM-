"""AI/ML temperature prediction records."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utcnow

if TYPE_CHECKING:  # pragma: no cover
    from app.models.container import Container
    from app.models.phc import PHC


class MLPrediction(Base):
    __tablename__ = "ml_predictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    phc_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("phcs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    container_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("containers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    current_temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_temp_c: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_fluctuation_c: Mapped[float] = mapped_column(Float, nullable=False)
    horizon_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    confidence_low_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_high_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, nullable=False)
    mae: Mapped[float | None] = mapped_column(Float, nullable=True)
    rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_simulated_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    phc: Mapped["PHC"] = relationship(lazy="joined")
    container: Mapped["Container"] = relationship(lazy="joined")
