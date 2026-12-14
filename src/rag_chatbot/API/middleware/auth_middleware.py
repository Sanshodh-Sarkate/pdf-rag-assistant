import os
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session ## help to communicate with db 

from rag_chatbot.API.services.auth_service import decode_access_token
from rag_chatbot.database.models import User, get_db
from rag_chatbot.config import is_local_mode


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


# def get_current_user_id():
#     auth_enabled = os.getenv("AUTH_ENABLED", "true").lower() == "true"
#     if is_local_mode() or not auth_enabled:
#       return "local"