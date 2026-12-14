from datetime import datetime
from pydantic import BaseModel, Field

## This schema defines what data the frontend must send when creating an API key.
class ApiKeyCreate(BaseModel):
    knowledge_base_id: str
    label: str = Field(..., min_length=1, max_length=100, examples=["Company Dashboard"])

#  schema defines the structure of the API key information returned by the backend.
class ApiKeyResponse(BaseModel):
    id: str
    knowledge_base_id: str
    label: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}

## inherte the APIkeyresponse and add the  rawkey
class ApiKeyCreatedResponse(ApiKeyResponse):
    raw_key: str