import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class Runbook(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "runbooks"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    steps_json: Mapped[str] = mapped_column(Text, default="[]")
    is_default: Mapped[bool] = mapped_column(default=False)
