from pydantic import BaseModel, Field


class SetupTestRequest(BaseModel):
    provider: str = Field(..., examples=["groq"])
    model: str | None = Field(default=None, examples=["openai/gpt-oss-20b"])
    api_key: str | None = Field(default=None)


class SetupTestResponse(BaseModel):
    ok: bool
    message: str
