import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class DRTest(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "dr_tests"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    test_type: Mapped[str] = mapped_column(String(50))  # sandbox, drill, validation
    status: Mapped[str] = mapped_column(
        String(50)
    )  # pending, provisioning, running, validating, teardown, completed, failed
    sandbox_vpc_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    target_region: Mapped[str] = mapped_column(String(50))
    results_json: Mapped[str] = mapped_column(Text, default="{}")
    rto_actual_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rpo_actual_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    auto_teardown: Mapped[bool] = mapped_column(Boolean, default=True)


class TestSchedule(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "test_schedules"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    schedule_type: Mapped[str] = mapped_column(
        String(50)
    )  # weekly, monthly, quarterly
    test_type: Mapped[str] = mapped_column(String(50), default="sandbox")
    next_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
