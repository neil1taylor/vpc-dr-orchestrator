import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class FailurePrediction(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "failure_predictions"

    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id"), nullable=True
    )
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("resources.id"), nullable=True
    )
    prediction_type: Mapped[str] = mapped_column(
        String(100)
    )  # rpo_breach, capacity_exhaustion, snapshot_failure, replication_lag
    probability: Mapped[float] = mapped_column(Float)  # 0.0 to 1.0
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )  # when the predicted event might happen
    confidence: Mapped[float] = mapped_column(Float)  # model confidence 0.0 to 1.0
    factors: Mapped[str] = mapped_column(
        Text, default="[]"
    )  # JSON array of contributing factors
    recommendation: Mapped[str] = mapped_column(Text, default="")
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
