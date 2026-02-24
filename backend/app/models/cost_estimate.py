import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class CostEstimateRecord(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "cost_estimates"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    tier: Mapped[str] = mapped_column(String(50))
    total_monthly: Mapped[float] = mapped_column(Float, default=0.0)
    breakdown_json: Mapped[str] = mapped_column(Text, default="{}")
    recommendations_json: Mapped[str] = mapped_column(Text, default="[]")
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
