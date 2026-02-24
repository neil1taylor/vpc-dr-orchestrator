import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class TerraformExecution(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "terraform_executions"

    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id"), nullable=True
    )
    execution_type: Mapped[str] = mapped_column(
        String(100)
    )  # agent_provision, topology_clone, topology_destroy
    status: Mapped[str] = mapped_column(
        String(50), default="pending"
    )  # pending, planning, applying, completed, failed
    plan_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    state_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
