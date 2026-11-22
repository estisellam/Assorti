"""Authentication request and response schemas."""

from datetime import datetime
from uuid import UUID

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field


def _bcrypt_password(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return value


BcryptPassword = Annotated[str, AfterValidator(_bcrypt_password)]


class RegisterRequest(BaseModel):
    """Payload for user registration."""

    email: EmailStr
    password: BcryptPassword = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=255)


class LoginRequest(BaseModel):
    """Payload for user login."""

    email: EmailStr
    password: BcryptPassword = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    """Public user profile returned by auth endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    display_name: str
    avatar_url: str | None = None
    style_preferences: dict | None = None
    created_at: datetime
    updated_at: datetime | None = None


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Token lifetime in seconds")


class ImageTokenResponse(BaseModel):
    """Short-lived, scoped token for authenticating <img> requests to /uploads."""

    token: str
    expires_in: int = Field(..., description="Token lifetime in seconds")


class UpdateProfileRequest(BaseModel):
    """Payload for updating the authenticated user's profile."""

    email: EmailStr
    first_name: str = Field(min_length=1, max_length=128)
    last_name: str = Field(default="", max_length=128)
    phone: str = Field(default="", max_length=32)
    birth_date: str = Field(default="", max_length=32)
    gender: str = Field(default="", max_length=32)
    address: str = Field(default="", max_length=255)
    city: str = Field(default="", max_length=128)
    postal_code: str = Field(default="", max_length=32)
    bio: str = Field(default="", max_length=1000)


class ChangePasswordRequest(BaseModel):
    """Payload for changing the authenticated user's password."""

    current_password: BcryptPassword = Field(min_length=1, max_length=128)
    new_password: BcryptPassword = Field(min_length=8, max_length=128)


class StylePreferencesRequest(BaseModel):
    """Payload for updating the authenticated user's curated style taste."""

    brands: list[str] = Field(default_factory=list, max_length=50)
    colors: list[str] = Field(default_factory=list, max_length=50)
    occasions: list[str] = Field(default_factory=list, max_length=50)
    seasons: list[str] = Field(default_factory=list, max_length=50)
    styles: list[str] = Field(default_factory=list, max_length=50)
