"""Calendar event write-side CQRS commands."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User
from app.schemas.calendar_event import CalendarEventCreate, CalendarEventUpdate


@dataclass(frozen=True, slots=True)
class CreateCalendarEventCommand:
    """Create a calendar event for the authenticated user."""

    user: User
    payload: CalendarEventCreate


@dataclass(frozen=True, slots=True)
class UpdateCalendarEventCommand:
    """Update a calendar event owned by the authenticated user."""

    user: User
    event_id: UUID
    payload: CalendarEventUpdate


@dataclass(frozen=True, slots=True)
class DeleteCalendarEventCommand:
    """Delete a calendar event owned by the authenticated user."""

    user: User
    event_id: UUID
