import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class ReplicationSchedule(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "replication_schedules"

    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id"), unique=True
    )
    status: Mapped[str] = mapped_column(
        String(50), default="active"
    )  # active, paused, error
    rpo_target_hours: Mapped[float] = mapped_column(Float, default=24.0)
    snapshot_interval_hours: Mapped[float] = mapped_column(Float, default=24.0)
    last_snapshot_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    next_snapshot_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    target_region: Mapped[str] = mapped_column(String(50), default="")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
