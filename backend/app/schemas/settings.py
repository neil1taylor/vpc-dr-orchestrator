from uuid import UUID

from pydantic import BaseModel


class AccountConnection(BaseModel):
    id: UUID
    name: str
    ibm_cloud_account_id: str
    status: str

    model_config = {"from_attributes": True}


class AccountConnectionCreate(BaseModel):
    name: str
    ibm_cloud_account_id: str
    api_key: str


class RegionResponse(BaseModel):
    name: str
    display_name: str
    status: str
