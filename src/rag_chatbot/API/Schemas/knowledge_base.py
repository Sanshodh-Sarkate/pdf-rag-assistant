from datetime import datetime
from pydantic import BaseModel, Field


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None


class KnowledgeBaseResponse(BaseModel):
    id: str
    name: str
    description: str | None
    owner_id: str
    created_at: datetime

    model_config = {"from_attributes": True}


class UrlIngestRequest(BaseModel):
    url: str = Field(..., examples=["https://example.com"])
    crawl: bool = False


class SourceResponse(BaseModel):
    id: str
    knowledge_base_id: str
    name_or_url: str
    source_type: str
    status: str
    error_message: str | None
    chunk_count: int
    created_at: datetime

    model_config = {"from_attributes": True}
