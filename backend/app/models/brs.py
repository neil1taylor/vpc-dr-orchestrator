import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class BRSConfig(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "brs_configs"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    connector_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    agent_vsi_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    policy_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    config_json: Mapped[str] = mapped_column(Text, default="{}")


class BRSBackup(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "brs_backups"

    brs_config_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("brs_configs.id"))
    backup_id: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(50))
    size_gb: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    retention_days: Mapped[int] = mapped_column(Integer, default=30)
