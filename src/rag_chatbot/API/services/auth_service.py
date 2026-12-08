import os  
from datetime import datetime , timedelta  , timezone
import bcrypt 
import jwt  

from dotenv import load_dotenv

load_dotenv() 
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hoursA

def _get_secret_key()->  str:
     secret = os.getenv('JWT_SECRET_KEY')
     if not secret:
         raise ValueError("JWT_SECRET_KEY is missing from .env file")
     return secret


def hash_password(password: str) -> str:
    """Hash a plain-text password with bcrypt."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")

def verify_password(plain_password: str, password_hash: str) -> bool:
    """Check whether a plain-text password matches its bcrypt hash."""
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(user_id: str, email: str) -> str:
    """Create a signed JWT access token for the user."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {"sub": user_id, "email": email, "exp": expire}
    return jwt.encode(payload, _get_secret_key(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Verify and decode a JWT access token."""
    return jwt.decode(token, _get_secret_key(), algorithms=[ALGORITHM])