import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class Snapshot(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "snapshots"

    resource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resources.id"))
    snapshot_crn: Mapped[str] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(50))  # pending, available, failed, expired
    region: Mapped[str] = mapped_column(String(50))
    size_gb: Mapped[int] = mapped_column(default=0)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    copied_to_region: Mapped[str | None] = mapped_column(String(50), nullable=True)
    retention_tier: Mapped[str | None] = mapped_column(String(50), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
