"""Kubernetes cluster, backup, and application models for IKS/ROKS protection."""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin


class K8sCluster(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "k8s_clusters"

    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id"), nullable=True
    )
    cluster_id: Mapped[str] = mapped_column(String(255), unique=True)  # IBM Cloud cluster ID
    name: Mapped[str] = mapped_column(String(255))
    region: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(50))
    provider: Mapped[str] = mapped_column(String(20))  # iks or roks
    version: Mapped[str] = mapped_column(String(50), default="")
    worker_count: Mapped[int] = mapped_column(Integer, default=0)
    last_backup_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Velero integration fields (Phase 3)
    velero_installed: Mapped[bool] = mapped_column(Boolean, default=False)
    velero_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    velero_backup_location: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )  # COS bucket for Velero

    backups: Mapped[list["K8sBackup"]] = relationship(back_populates="cluster")
    applications: Mapped[list["K8sApplication"]] = relationship(back_populates="cluster")
    application: Mapped["Application | None"] = relationship()  # noqa: F821


class K8sBackup(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "k8s_backups"

    cluster_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("k8s_clusters.id"))
    backup_type: Mapped[str] = mapped_column(String(20))  # config, pv, full
    status: Mapped[str] = mapped_column(String(50))  # pending, running, completed, failed
    cos_bucket: Mapped[str | None] = mapped_column(String(255), nullable=True)
    cos_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    cluster: Mapped["K8sCluster"] = relationship(back_populates="backups")


class K8sApplication(UUIDMixin, TimestampMixin, Base):
    """Namespace-level application within a K8s cluster, protected by Velero."""

    __tablename__ = "k8s_applications"

    cluster_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("k8s_clusters.id"))
    namespace: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(255))
    backup_schedule: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )  # cron expression
    velero_schedule_name: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    last_backup_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(50), default="discovered"
    )  # discovered, protected, backup_failed

    cluster: Mapped["K8sCluster"] = relationship(back_populates="applications")
