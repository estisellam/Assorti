"""Authentication query handlers delegating to AuthService."""

from app.cqrs.queries.auth import GetCurrentUserQuery
from app.schemas.auth import UserResponse
from app.services.auth_service import AuthService


class GetCurrentUserQueryHandler:
    """Handle GetCurrentUserQuery via the auth service."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth_service = auth_service

    def handle(self, query: GetCurrentUserQuery) -> UserResponse:
        """Return the authenticated user's profile."""
        return self._auth_service.get_current_user_profile(query.user)
