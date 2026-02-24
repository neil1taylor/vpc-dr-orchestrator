"""Pydantic schemas for continuous replication API endpoints."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class SetupContinuousReplicationRequest(BaseModel):
    """Request body for setting up a new continuous replication stream."""

    replication_type: str = Field(
        ...,
        description="Type of replication: db_streaming, file_sync, or block_mirror",
        examples=["db_streaming"],
    )
    source_config: str = Field(
        ...,
        description="JSON string describing the source endpoint configuration",
    )
    target_config: str = Field(
        ...,
        description="JSON string describing the target endpoint configuration",
    )
    agent_id: UUID | None = Field(
        default=None,
        description="Optional DR Agent UUID responsible for this replication stream",
    )


class ContinuousReplicationResponse(BaseModel):
    """Response model for a continuous replication record."""

    id: UUID
    application_id: UUID
    replication_type: str
    source_config: str
    target_config: str
    status: str
    lag_seconds: float | None = None
    lag_bytes: int | None = None
    agent_id: UUID | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ContinuousReplicationStatusResponse(BaseModel):
    """Status summary for a single replication stream (from service dict output)."""

    replication_id: str
    application_id: str
    replication_type: str
    status: str
    lag_seconds: float | None = None
    lag_bytes: int | None = None
    agent_id: str | None = None
    created_at: str
    updated_at: str


class ContinuousReplicationStatusListResponse(BaseModel):
    """List of replication status entries for an application."""

    items: list[ContinuousReplicationStatusResponse]
    total: int


class ReplicationLagResponse(BaseModel):
    """Lag metrics for a replication stream."""

    replication_id: str
    status: str
    replication_type: str
    lag_seconds: float | None = None
    lag_bytes: int | None = None
    updated_at: str
