"""Authentication / profile write-side CQRS commands."""

from dataclasses import dataclass

from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    StylePreferencesRequest,
    UpdateProfileRequest,
)


@dataclass(frozen=True, slots=True)
class RegisterUserCommand:
    """Register a new user account."""

    payload: RegisterRequest


@dataclass(frozen=True, slots=True)
class CreateInviteCommand:
    """Create a single-use invite link for the authenticated owner."""

    user: User


@dataclass(frozen=True, slots=True)
class RegisterWithInviteCommand:
    """Register a new user from an invite link."""

    token: str
    payload: RegisterRequest


@dataclass(frozen=True, slots=True)
class AcceptTermsCommand:
    """Record that the authenticated user accepted the terms."""

    user: User


@dataclass(frozen=True, slots=True)
class LoginUserCommand:
    """Authenticate a user and issue an access token."""

    payload: LoginRequest


@dataclass(frozen=True, slots=True)
class ChangePasswordCommand:
    """Change the authenticated user's password."""

    user: User
    payload: ChangePasswordRequest


@dataclass(frozen=True, slots=True)
class UpdateProfileCommand:
    """Update the authenticated user's profile."""

    user: User
    payload: UpdateProfileRequest


@dataclass(frozen=True, slots=True)
class UpdateStylePreferencesCommand:
    """Update the authenticated user's curated style taste."""

    user: User
    payload: StylePreferencesRequest


@dataclass(frozen=True, slots=True)
class UploadAvatarCommand:
    """Upload or replace the authenticated user's avatar image."""

    user: User
    filename: str | None
    content_type: str | None
    content: bytes


@dataclass(frozen=True, slots=True)
class DeleteAvatarCommand:
    """Remove the authenticated user's avatar image."""

    user: User


@dataclass(frozen=True, slots=True)
class DeleteAccountCommand:
    """Permanently delete the authenticated user's account and associated data."""

    user: User
