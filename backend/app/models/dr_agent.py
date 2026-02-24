import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class DRAgent(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "dr_agents"

    vsi_id: Mapped[str] = mapped_column(String(255))
    region: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(50), default="pending")
    last_heartbeat: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    capabilities_json: Mapped[str] = mapped_column(Text, default="[]")
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
