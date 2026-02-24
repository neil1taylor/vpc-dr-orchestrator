"""Anomaly detection models — baselines and detected anomalies."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class ResourceBaseline(UUIDMixin, TimestampMixin, Base):
    """Rolling statistical baseline for a resource metric.

    Tracks mean and standard deviation over a configurable window so that
    the anomaly detector can flag values that deviate significantly.
    """

    __tablename__ = "resource_baselines"

    resource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("resources.id"))
    metric_name: Mapped[str] = mapped_column(
        String(100)
    )  # snapshot_size, change_rate, entropy
    baseline_mean: Mapped[float] = mapped_column(Float, default=0.0)
    baseline_stddev: Mapped[float] = mapped_column(Float, default=0.0)
    sample_count: Mapped[int] = mapped_column(Integer, default=0)
    window_days: Mapped[int] = mapped_column(Integer, default=30)
    last_updated: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AnomalyDetection(UUIDMixin, TimestampMixin, Base):
    """A detected anomaly for a resource or application.

    Records the metric value, the baseline it was compared against, the
    z-score, and human-readable details.
    """

    __tablename__ = "anomaly_detections"

    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("resources.id"), nullable=True
    )
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("applications.id"), nullable=True
    )
    anomaly_type: Mapped[str] = mapped_column(
        String(100)
    )  # snapshot_size_spike, change_rate_spike, entropy_change, missed_snapshot
    severity: Mapped[str] = mapped_column(
        String(20)
    )  # critical, warning, info
    metric_value: Mapped[float] = mapped_column(Float, default=0.0)
    baseline_value: Mapped[float] = mapped_column(Float, default=0.0)
    z_score: Mapped[float] = mapped_column(Float, default=0.0)
    details: Mapped[str] = mapped_column(Text, default="{}")  # JSON
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
