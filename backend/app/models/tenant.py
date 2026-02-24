import uuid

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class Tenant(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(255))
    slug: Mapped[str] = mapped_column(String(255), unique=True)
    tenant_type: Mapped[str] = mapped_column(
        String(50)
    )  # direct, msp_parent, msp_child
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id"), nullable=True
    )
    settings_json: Mapped[str] = mapped_column(Text, default="{}")
    max_applications: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_accounts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), default="active"
    )  # active, suspended, deleted

    # Self-referential relationship for MSP parent/child
    children: Mapped[list["Tenant"]] = relationship(
        back_populates="parent",
        foreign_keys="Tenant.parent_id",
    )
    parent: Mapped["Tenant | None"] = relationship(
        back_populates="children",
        remote_side="Tenant.id",
        foreign_keys="Tenant.parent_id",
    )
