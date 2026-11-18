"""Profile desktop model."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.api_client import ApiClient
from core.auth_session import AuthSession
from shared.base import BaseModel


def profile_form_from_user(user: dict[str, Any]) -> dict[str, str]:
    """Map backend user data into editable profile form values."""
    profile = (user.get("style_preferences") or {}).get("profile") or {}
    display_name = str(user.get("display_name") or "").strip()
    name_parts = display_name.split(None, 1)
    default_first = name_parts[0] if name_parts else ""
    default_last = name_parts[1] if len(name_parts) > 1 else ""

    return {
        "first_name": str(profile.get("first_name") or default_first),
        "last_name": str(profile.get("last_name") or default_last),
        "email": str(user.get("email") or ""),
        "phone": str(profile.get("phone") or ""),
        "birth_date": str(profile.get("birth_date") or ""),
        "gender": str(profile.get("gender") or ""),
        "address": str(profile.get("address") or ""),
        "city": str(profile.get("city") or ""),
        "postal_code": str(profile.get("postal_code") or ""),
    }


class ProfileModel(BaseModel):
    """Load and mutate profile data through the backend API."""

    def __init__(self, api_client: ApiClient, session: AuthSession) -> None:
        self._api_client = api_client
        self._session = session

    def get_profile(self) -> dict[str, Any]:
        """Return the authenticated user's profile."""
        return self._api_client.get("/auth/me", access_token=self._access_token())

    def update_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Persist profile changes for the authenticated user."""
        return self._api_client.put(
            "/auth/me",
            payload,
            access_token=self._access_token(),
        )

    def upload_avatar(self, image_path: Path) -> dict[str, Any]:
        """Upload or replace the authenticated user's profile photo."""
        return self._api_client.upload(
            "/auth/me/avatar",
            "image",
            image_path,
            access_token=self._access_token(),
        )

    def delete_avatar(self) -> dict[str, Any]:
        """Remove the authenticated user's profile photo."""
        return self._api_client.delete(
            "/auth/me/avatar",
            access_token=self._access_token(),
        )

    def change_password(self, current_password: str, new_password: str) -> None:
        """Change the authenticated user's password."""
        self._api_client.put(
            "/auth/me/password",
            {
                "current_password": current_password,
                "new_password": new_password,
            },
            access_token=self._access_token(),
        )

    def resolve_media_url(self, path: str | None) -> str | None:
        """Resolve backend media paths for display."""
        return self._api_client.media_url(path)

    def load_media(self, url: str) -> bytes:
        """Load image bytes for profile media."""
        return self._api_client.get_bytes(url)

    def _access_token(self) -> str:
        if self._session.access_token is None:
            raise RuntimeError("Desktop session is not authenticated.")
        return self._session.access_token
