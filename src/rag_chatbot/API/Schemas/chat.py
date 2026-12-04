from datetime import datetime
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    knowledge_base_id: str
    question: str = Field(..., min_length=1)
    session_id: str | None = None
    provider: str | None = None
    model: str | None = None
    api_key: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    answer: str


class ChatSessionResponse(BaseModel):
    id: str
    knowledge_base_id: str
    title: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChatMessageResponse(BaseModel):
    id: str
    session_id: str
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}
