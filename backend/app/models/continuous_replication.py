"""Continuous replication model for Always On (Continuous) tier."""

import uuid

from sqlalchemy import BigInteger, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class ContinuousReplication(UUIDMixin, TimestampMixin, Base):
    """Tracks a continuous replication stream between source and target.

    Used by the Continuous (Always On) DR tier to maintain near-zero RPO
    via database streaming, file sync, or block-level mirroring.
    """

    __tablename__ = "continuous_replications"

    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id"))
    replication_type: Mapped[str] = mapped_column(
        String(50)
    )  # db_streaming, file_sync, block_mirror
    source_config: Mapped[str] = mapped_column(Text)  # JSON configuration for source
    target_config: Mapped[str] = mapped_column(Text)  # JSON configuration for target
    lag_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    lag_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(
        String(50), default="initializing"
    )  # initializing, active, lagging, failed, stopped
    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("dr_agents.id"), nullable=True
    )
