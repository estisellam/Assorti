"""Authentication / profile read-side CQRS queries."""

from dataclasses import dataclass

from app.models.user import User


@dataclass(frozen=True, slots=True)
class GetCurrentUserQuery:
    """Return the authenticated user's profile."""

    user: User


# Alias used in documentation / university naming.
GetUserProfileQuery = GetCurrentUserQuery
