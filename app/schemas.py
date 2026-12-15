from pydantic import BaseModel, Field, field_validator, EmailStr
from datetime import datetime

# -----------------------------
# Registration
# -----------------------------

class UserCreate(BaseModel):

    username: str = Field(
        min_length=3,
        max_length=50
    )

    email: EmailStr

    password: str = Field(
        min_length=8,
        max_length=128
    )

# -----------------------------
# User response
# -----------------------------

class UserResponse(BaseModel):

    id: int
    username: str
    email: str

    class Config:
        from_attributes = True


# -----------------------------
# Login
# -----------------------------

class LoginRequest(BaseModel):

    username: str
    password: str


# -----------------------------
# JWT response
# -----------------------------

class TokenResponse(BaseModel):

    access_token: str
    refresh_token: str
    token_type: str

class ChatCreate(BaseModel):
    user_id: int  = Field(
        ge=1
    )


class ChatResponse(BaseModel):
    id: int

    class Config:
        from_attributes = True

class MessageCreate(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=2000
    )

    @field_validator("message")
    @classmethod
    def validate_message(cls, value):
        if not value.strip():
            raise ValueError("Message cannot contain only whitespace")

        return value

class MessageResponse(BaseModel):

    id: int
    chat_id: int
    sender_id: int
    sender_username: str
    message: str | None
    message_type: str
    file_id: str | None
    file_name: str | None
    file_size: int | None
    mime_type: str | None
    created_at: datetime

class ChatListResponse(BaseModel):

    chat_id: int
    user_id: int
    username: str

class UserSearchResponse(BaseModel):
    id: int
    username: str

class MessageUpdate(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=2000
    )
    @field_validator("message")
    @classmethod
    def validate_message(cls, value):
        if not value.strip():
            raise ValueError("Message cannot contain only whitespace")

        return value

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class PasswordResetRequest(BaseModel):
    email: EmailStr

class PasswordResetConfirm(BaseModel):
    reset_token: str

    new_password: str = Field(
        min_length=8,
        max_length=128
    )

class UsernameUpdate(BaseModel):
    username: str = Field(min_length=3, max_length=50)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Username cannot be empty")

        return value

class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1)
