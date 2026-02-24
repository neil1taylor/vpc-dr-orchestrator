import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class RecoveryEvent(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "recovery_events"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    event_type: Mapped[str] = mapped_column(String(50))  # failover, failback, test
    status: Mapped[str] = mapped_column(String(50))  # pending, running, completed, failed
    initiated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )
    target_region: Mapped[str] = mapped_column(String(50))
    progress_pct: Mapped[int] = mapped_column(default=0)
    narrative: Mapped[str] = mapped_column(Text, default="")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("recovery_events.id"), nullable=True
    )
    steps_json: Mapped[str | None] = mapped_column(Text, nullable=True)
