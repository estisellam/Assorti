"""Runtime-only authentication session for the desktop application."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AuthSession:
    """Keep authentication data in memory for the current desktop process."""

    access_token: str | None = None
    current_user: dict[str, Any] | None = field(default=None)

    def is_authenticated(self) -> bool:
        """Return True when the session has an access token."""
        return self.access_token is not None

    def set_authenticated(
        self,
        access_token: str,
        current_user: dict[str, Any] | None = None,
    ) -> None:
        """Store authenticated state in runtime memory only."""
        self.access_token = access_token
        self.current_user = current_user

    def refresh(self, current_user: dict[str, Any]) -> None:
        """Update the in-memory current user for future refresh support."""
        self.current_user = current_user

    def clear(self) -> None:
        """Clear the runtime authentication state."""
        self.access_token = None
        self.current_user = None
