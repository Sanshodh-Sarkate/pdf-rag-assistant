import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from rag_chatbot.API.Schemas.api_keys_schema import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyResponse,
)
from rag_chatbot.API.middleware.auth_middleware import get_current_user_id
from rag_chatbot.database.models import ApiKey, KnowledgeBase, get_db

# router path   
router = APIRouter(prefix="/api/keys", tags=["API Keys"])

## Hash the genrated rakey and store into DB 
def hash_api_key(raw_key: str) -> str:
    """Return SHA-256 hex digest of an API key."""
    return hashlib.sha256(raw_key.strip().encode("utf-8")).hexdigest()


## this find the Kb id  
def _get_owned_kb(db: Session, kb_id: str, user_id: str) -> KnowledgeBase:
    kb = (
        db.query(KnowledgeBase)
        .filter(KnowledgeBase.id == kb_id, KnowledgeBase.owner_id == user_id)
        .first()
    )
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    return kb

#    create the  API key - Raw_key
@router.post("", response_model=ApiKeyCreatedResponse, status_code=201)
def create_api_key(
    payload: ApiKeyCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """Generate a new API key scoped to a Knowledge Base."""
    _get_owned_kb(db, payload.knowledge_base_id, user_id)

    raw_key = f"rag_live_{secrets.token_urlsafe(32)}"
    api_key = ApiKey(
        knowledge_base_id=payload.knowledge_base_id,
        label=payload.label.strip(),
        key_hash=hash_api_key(raw_key),
        is_active=True,
    )
    db.add(api_key)
    db.commit()
    db.refresh(api_key)

    return ApiKeyCreatedResponse(
        id=api_key.id,
        knowledge_base_id=api_key.knowledge_base_id,
        label=api_key.label,
        is_active=api_key.is_active,
        created_at=api_key.created_at,
        raw_key=raw_key,
    )

    return ApiKeyCreatedResponse(
        id=api_key.id,
        knowledge_base_id=api_key.knowledge_base_id,
        label=api_key.label,
        is_active=api_key.is_active,
        created_at=api_key.created_at,
        raw_key=raw_key,
    )

# get All Api_key 
@router.get("", response_model=list[ApiKeyResponse])
def list_api_keys(
    kb_id: str = Query(..., description="Knowledge Base ID"),
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """List all API keys for a Knowledge Base owned by the current user."""
    _get_owned_kb(db, kb_id, user_id)
    return (
        db.query(ApiKey)
        .filter(ApiKey.knowledge_base_id == kb_id)
        .order_by(ApiKey.created_at.desc())
        .all()
    )

# DELETE API KEY  
@router.delete("/{key_id}", status_code=204)
def delete_api_key(
    key_id: str,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user_id),
):
    """Revoke/delete an API key owned by the current user."""
    api_key = (
        db.query(ApiKey)
        .join(KnowledgeBase, ApiKey.knowledge_base_id == KnowledgeBase.id)
        .filter(ApiKey.id == key_id, KnowledgeBase.owner_id == user_id)
        .first()
    )
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    db.delete(api_key)
    db.commit()