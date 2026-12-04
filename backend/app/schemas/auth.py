"""Authentication request and response schemas."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field


def _bcrypt_password(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return value


BcryptPassword = Annotated[str, AfterValidator(_bcrypt_password)]


def _style_tag_list(values: list[str]) -> list[str]:
    """Normalize a user-editable style-preference list (colours/styles/brands/...).

    These lists accept free-text user-defined values (not a fixed enum), so this
    trims and bounds them instead of rejecting input: trim whitespace, drop
    anything empty after trimming, truncate to 40 characters, deduplicate
    case-insensitively (keeping the first occurrence's casing), and cap the list
    at 30 entries.
    """
    seen: set[str] = set()
    normalized: list[str] = []
    for raw in values:
        trimmed = raw.strip()[:40].strip()
        if not trimmed:
            continue
        key = trimmed.casefold()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(trimmed)
        if len(normalized) >= 30:
            break
    return normalized


StyleTagList = Annotated[list[str], AfterValidator(_style_tag_list)]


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
    terms_accepted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None


class InviteCreatedResponse(BaseModel):
    """Link the owner shares so someone can create an account."""

    invite_url: str
    expires_at: datetime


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
    """Payload for updating the authenticated user's curated style taste.

    Each list accepts free-text, user-defined values (not a fixed enum) —
    StyleTagList trims, truncates, deduplicates, and bounds them to 30 entries.
    """

    brands: StyleTagList = Field(default_factory=list)
    colors: StyleTagList = Field(default_factory=list)
    occasions: StyleTagList = Field(default_factory=list)
    seasons: StyleTagList = Field(default_factory=list)
    styles: StyleTagList = Field(default_factory=list)
