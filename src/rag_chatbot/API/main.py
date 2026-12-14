from fastapi import FastAPI

## THis help  to send the request to deffrent origin(frontend)
from fastapi.middleware.cors import CORSMiddleware  

from pathlib import Path
from fastapi.responses import FileResponse
from rag_chatbot.API.Schemas.setup import SetupTestRequest, SetupTestResponse
from rag_chatbot.API.routes import auth, chat, knowledge_base, setup , api_keys
from rag_chatbot.chains.llm import get_llm

app = FastAPI(
    title="Reusable RAG Chatbot API",
    version="0.1.0",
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
app.include_router(auth.router)

## knowledge bases router
app.include_router(knowledge_base.router)

## Chat router
app.include_router(chat.router)
app.include_router(setup.router)

# create the API key  
app.include_router(api_keys.router)
# test rapi
@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}

# Path to the standalone embeddable chat widget script
WIDGET_PATH = Path(__file__).resolve().parent / "static" / "widget.js"


# Serve widget.js so external websites can embed the chatbot with one <script> tag
@app.get("/widget.js", tags=["Widget"])
def get_widget_js():
    """Serve the self-contained embeddable chatbot widget script."""
    return FileResponse(WIDGET_PATH, media_type="application/javascript")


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