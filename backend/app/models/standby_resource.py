import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class StandbyResource(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "standby_resources"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    source_resource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resources.id"))
    target_vsi_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    target_region: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(
        String(50), default="pending"
    )  # pending, provisioning, ready, active, failed, decommissioned
    sync_status: Mapped[str] = mapped_column(
        String(50), default="pending"
    )  # pending, syncing, synced, failed
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    terraform_execution_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("terraform_executions.id"), nullable=True
    )
    config_json: Mapped[str] = mapped_column(Text, default="{}")
