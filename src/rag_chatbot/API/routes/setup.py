import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from rag_chatbot.chains.llm import get_llm
from rag_chatbot.config import (
    get_app_mode,
    is_local_mode,
    load_local_config,
    save_local_config,
)

router = APIRouter(prefix="/api/setup", tags=["Setup"])


class LocalSetupRequest(BaseModel):
    provider: str
    api_key: str
    model: str | None = None


@router.get("/status")
def get_setup_status():
    """Return current app mode and whether local LLM config is ready."""
    cfg = load_local_config() if is_local_mode() else {}
    auth_enabled = (not is_local_mode()) and (
        os.getenv("AUTH_ENABLED", "true").lower() == "true"
    )
    return {
        "app_mode": get_app_mode(),
        "auth_enabled": auth_enabled,
        "configured": bool(cfg.get("api_key")) if is_local_mode() else True,
        "provider": cfg.get("provider"),
        "model": cfg.get("model"),
    }


@router.post("/save")
def save_setup(payload: LocalSetupRequest):
    """Validate and save LLM provider/model/API key for local desktop mode."""
    if not payload.api_key.strip():
        raise HTTPException(status_code=400, detail="API key is required.")

    try:
        llm = get_llm(
            provider=payload.provider,
            model=payload.model,
            api_key=payload.api_key,
            streaming=False,
        )
        llm.invoke("Say OK")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"LLM test failed: {e}")

    saved = save_local_config(payload.provider, payload.api_key, payload.model)
    return {
        "status": "saved",
        "provider": saved["provider"],
        "model": saved["model"],
    }
