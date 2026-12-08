from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from rag_chatbot.API.Schemas.setup import SetupTestRequest, SetupTestResponse
from rag_chatbot.API.routes import chat, knowledge_base
from rag_chatbot.chains.llm import get_llm
from rag_chatbot.database.models import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize PostgreSQL tables when the server starts."""
    init_db()
    yield


app = FastAPI(
    title="Reusable RAG Chatbot API",
    version="0.1.0",
    lifespan=lifespan,
)

# Allow React frontend / desktop window to call this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(knowledge_base.router)
app.include_router(chat.router)


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}


@app.post("/api/setup/test", response_model=SetupTestResponse, tags=["Setup"])
def test_llm_connection(payload: SetupTestRequest):
    """Test whether the provided LLM provider/model/API key works."""
    try:
        llm = get_llm(
            provider=payload.provider,
            model=payload.model,
            api_key=payload.api_key,
            streaming=False,
        )
        llm.invoke("Say OK")
        return SetupTestResponse(ok=True, message="LLM connection successful.")
    except Exception as e:
        return SetupTestResponse(ok=False, message=str(e))