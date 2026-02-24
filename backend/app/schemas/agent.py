from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class AgentRegisterRequest(BaseModel):
    vsi_id: str
    region: str
    account_id: UUID
    capabilities: list[str] = []


class AgentCommandRequest(BaseModel):
    command: str
    params: dict = {}


class AgentResponse(BaseModel):
    id: UUID
    vsi_id: str
    region: str
    status: str
    last_heartbeat: datetime | None
    capabilities_json: str
    account_id: UUID

    model_config = {"from_attributes": True}
