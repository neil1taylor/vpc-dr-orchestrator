from uuid import UUID

from pydantic import BaseModel


class AlertResponse(BaseModel):
    id: UUID
    application_id: UUID | None
    severity: str
    title: str
    message: str
    status: str

    model_config = {"from_attributes": True}


class AlertAcknowledge(BaseModel):
    user_id: UUID
