import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class DriftCheck(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "drift_checks"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    status: Mapped[str] = mapped_column(String(50))  # pending, running, completed, failed
    drifts_found: Mapped[int] = mapped_column(default=0)
    drifts_json: Mapped[str] = mapped_column(Text, default="[]")
    checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
