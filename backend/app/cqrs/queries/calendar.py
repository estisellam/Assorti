"""Calendar event read-side CQRS queries."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User


@dataclass(frozen=True, slots=True)
class GetCalendarEventsQuery:
    """Return calendar events for the authenticated user."""

    user: User
    upcoming_only: bool = False
    limit: int | None = None


@dataclass(frozen=True, slots=True)
class GetCalendarEventQuery:
    """Return a single calendar event by identifier."""

    user: User
    event_id: UUID
