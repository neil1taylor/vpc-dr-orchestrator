import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class Integration(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "integrations"

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    integration_type: Mapped[str] = mapped_column(
        String(50)
    )  # slack, pagerduty, webhook
    config_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(50), default="active")
    name: Mapped[str] = mapped_column(String(255))
