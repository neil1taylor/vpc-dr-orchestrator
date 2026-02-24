import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Application(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "applications"

    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    tier: Mapped[str] = mapped_column(String(50))  # essential, business, critical, always_on
    status: Mapped[str] = mapped_column(String(50), default="active")
    source_region: Mapped[str] = mapped_column(String(50))
    target_region: Mapped[str] = mapped_column(String(50))
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    confidence_score: Mapped[int] = mapped_column(default=0)

    resources: Mapped[list["Resource"]] = relationship(back_populates="application")  # noqa: F821
