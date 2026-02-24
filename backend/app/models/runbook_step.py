import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class RunbookStep(UUIDMixin, TimestampMixin, Base):
    """Reusable step in the step library."""

    __tablename__ = "runbook_steps"

    name: Mapped[str] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(
        String(100)
    )  # dns_update, lb_activate, health_check, script, wait, approval_gate, notification
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(
        String(100)
    )  # networking, validation, recovery, notification, control
    params_schema_json: Mapped[str] = mapped_column(Text, default="{}")
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=True)
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("accounts.id"), nullable=True
    )


class RunbookExecution(UUIDMixin, TimestampMixin, Base):
    """Tracks individual runbook execution."""

    __tablename__ = "runbook_executions"

    runbook_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("runbooks.id"))
    recovery_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("recovery_events.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(50)
    )  # running, completed, failed, cancelled
    current_step: Mapped[int] = mapped_column(Integer, default=0)
    total_steps: Mapped[int] = mapped_column(Integer, default=0)
    execution_log_json: Mapped[str] = mapped_column(Text, default="[]")
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
