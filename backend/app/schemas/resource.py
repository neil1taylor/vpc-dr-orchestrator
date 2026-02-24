from uuid import UUID

from pydantic import BaseModel


class ResourceResponse(BaseModel):
    id: UUID
    crn: str
    name: str
    resource_type: str
    region: str
    vpc_id: str
    status: str
    application_id: UUID | None
    account_id: UUID

    model_config = {"from_attributes": True}
