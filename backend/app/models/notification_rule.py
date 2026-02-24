import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class NotificationRule(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "notification_rules"

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    integration_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("integrations.id"))
    event_types_json: Mapped[str] = mapped_column(
        Text, default="[]"
    )  # JSON array: alert_created, recovery_started, recovery_completed, etc.
    severity_filter: Mapped[str | None] = mapped_column(String(50), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
