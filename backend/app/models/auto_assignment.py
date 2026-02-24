"""Auto-assignment rules and file share models for automated resource grouping."""

import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class AutoAssignmentRule(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "auto_assignment_rules"

    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    name: Mapped[str] = mapped_column(String(255))
    rule_type: Mapped[str] = mapped_column(String(50))  # tag, name_pattern, vpc, subnet
    match_key: Mapped[str] = mapped_column(String(255))  # e.g. "env"
    match_value: Mapped[str] = mapped_column(String(255))  # e.g. "production"
    target_application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("applications.id")
    )
    priority: Mapped[int] = mapped_column(Integer, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)

    application: Mapped["Application | None"] = relationship()  # noqa: F821


class FileShare(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "file_shares"

    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("resources.id"), nullable=True
    )
    share_id: Mapped[str] = mapped_column(String(255), unique=True)  # IBM Cloud share ID
    name: Mapped[str] = mapped_column(String(255))
    region: Mapped[str] = mapped_column(String(50))
    zone: Mapped[str] = mapped_column(String(50))
    size_gb: Mapped[int] = mapped_column(Integer, default=0)
    iops: Mapped[int] = mapped_column(Integer, default=0)
    profile: Mapped[str] = mapped_column(String(100), default="")
    replication_role: Mapped[str] = mapped_column(
        String(20), default="none"
    )  # source, replica, none
    replica_share_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="available")

    resource: Mapped["Resource | None"] = relationship()  # noqa: F821
