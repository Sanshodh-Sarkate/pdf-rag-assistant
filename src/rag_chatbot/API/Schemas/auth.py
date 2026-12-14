from datetime import datetime
from pydantic import BaseModel, Field

## Register Schema
class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str

## after login successfull then send the token to user
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

## Send the user response after register user
class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    created_at: datetime

    model_config = {"from_attributes": True}


    