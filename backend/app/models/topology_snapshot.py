import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class TopologySnapshot(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "topology_snapshots"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    source_topology: Mapped[str] = mapped_column(Text, nullable=False)  # JSON
    target_topology: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    terraform_hcl: Mapped[str | None] = mapped_column(Text, nullable=True)
    drift_status: Mapped[str] = mapped_column(
        String(50), default="unknown"
    )  # unknown, clean, drifted
    snapshot_type: Mapped[str] = mapped_column(
        String(50), default="manual"
    )  # manual, scheduled, drift_check
