import os
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Header, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session ## help to communicate with db 

from rag_chatbot.API.services.auth_service import decode_access_token
from rag_chatbot.database.models import User, get_db ,  ApiKey, KnowledgeBase
from rag_chatbot.config import is_local_mode

# convert the incoming api key into SHA256 hash 
import hashlib
load_dotenv()

security = HTTPBearer(auto_error=False)

## It checks the user's authentication token, verifies whether it is valid, and identifies which user is making the request.
def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> str:
    """Return current user's ID (or 'local' when in local mode or AUTH_ENABLED=false)."""
    auth_enabled = os.getenv("AUTH_ENABLED", "true").lower() == "true"
    if is_local_mode() or not auth_enabled:
        return "local"

    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token",
        )

    try:
        ## decode  the access token
        payload = decode_access_token(credentials.credentials)
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
            )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user.id


## authenticate the api key is valid 
def resolve_chat_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(security), ## resived credential from header
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> dict:
    """Authenticate chat requests via either X-API-Key or Bearer JWT."""
    if x_api_key:
        # convert the raw_key into the SHA256 hash 
        key_hash = hashlib.sha256(x_api_key.strip().encode("utf-8")).hexdigest()

        # check in db : where return me the perticular api key belong to the which 
        # knowedge base and apikey status =  true
        row = (
            db.query(ApiKey, KnowledgeBase)
            .join(KnowledgeBase, ApiKey.knowledge_base_id == KnowledgeBase.id)
            .filter(ApiKey.key_hash == key_hash, ApiKey.is_active.is_(True))
            .first()
        )
        if not row:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or inactive API key",
            )
        api_key, kb = row
        return {"user_id": kb.owner_id, "scoped_kb_id": api_key.knowledge_base_id}

    user_id = get_current_user_id(credentials=credentials, db=db)
    return {"user_id": user_id, "scoped_kb_id": None}

# def get_current_user_id():
#     auth_enabled = os.getenv("AUTH_ENABLED", "true").lower() == "true"
#     if is_local_mode() or not auth_enabled:
#       return "local"