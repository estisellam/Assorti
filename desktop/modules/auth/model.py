"""Login model for the desktop MVP module."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.api_client import ApiClient
from shared.base import BaseModel


@dataclass(frozen=True)
class LoginResult:
    """Authenticated login response data."""

    access_token: str
    user: dict[str, Any]


class LoginModel(BaseModel):
    """Handle login data access for the presenter."""

    def __init__(self, api_client: ApiClient) -> None:
        self._api_client = api_client

    def login(self, email: str, password: str) -> LoginResult:
        """Authenticate through the existing backend login endpoint."""
        token_response = self._api_client.login(email, password)
        access_token = str(token_response["access_token"])
        user = {"email": email}
        return LoginResult(access_token=access_token, user=user)

    def register(self, email: str, password: str, display_name: str) -> dict[str, Any]:
        """Register a new user through the existing backend register endpoint."""
        return self._api_client.register(
            email=email,
            password=password,
            display_name=display_name,
        )
