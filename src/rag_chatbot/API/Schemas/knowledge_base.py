from datetime import datetime
from pydantic import BaseModel, Field

# for the  kb  create schema 
class KnowledgeBaseCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None

## This is  for the KB response 
class KnowledgeBaseResponse(BaseModel):
    id: str
    name: str
    description: str | None
    owner_id: str
    created_at: datetime

    model_config = {"from_attributes": True}

## This schema for the url request
class UrlIngestRequest(BaseModel):
    url: str = Field(..., examples=["https://example.com"])
    crawl: bool = False
    use_browser: bool = False  # Use Playwright browser session for JS or login-gated sites

## This for the  webLoging request 
class WebLoginRequest(BaseModel):
    """Request body for opening an interactive browser login window."""

    url: str = Field(..., examples=["https://example.com"])

## response schmea for WebSession api  
class WebSessionResponse(BaseModel):
    """Indicates whether a saved browser login session exists for a URL's domain."""

    url: str
    has_session: bool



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
