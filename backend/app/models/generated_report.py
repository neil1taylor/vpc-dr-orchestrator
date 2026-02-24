import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class GeneratedReport(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "generated_reports"

    report_type: Mapped[str] = mapped_column(
        String(100)
    )  # executive, compliance, cost
    format: Mapped[str] = mapped_column(String(20), default="json")  # json, pdf
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    title: Mapped[str] = mapped_column(String(255))
    content_json: Mapped[str] = mapped_column(Text, default="{}")
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
