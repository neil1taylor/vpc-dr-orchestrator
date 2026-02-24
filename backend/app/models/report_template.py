
from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class ReportTemplate(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "report_templates"

    tenant_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    name: Mapped[str] = mapped_column(String(255))
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(20), default="#0f62fe")
    secondary_color: Mapped[str] = mapped_column(String(20), default="#393939")
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    header_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    footer_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    sections_json: Mapped[str] = mapped_column(
        Text, default="[]"
    )  # JSON array of section identifiers to include
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
