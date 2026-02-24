import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Resource(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "resources"

    crn: Mapped[str] = mapped_column(String(512), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    resource_type: Mapped[str] = mapped_column(String(100))  # vsi, volume, subnet, etc.
    region: Mapped[str] = mapped_column(String(50))
    vpc_id: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(50))
    raw_data: Mapped[str] = mapped_column(Text, default="{}")
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id"), nullable=True
    )
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("accounts.id"))
    recovery_group: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recovery_order: Mapped[int | None] = mapped_column(Integer, nullable=True)

    application: Mapped["Application | None"] = relationship(back_populates="resources")  # noqa: F821
