"""Calendar day assignment write-side commands."""

from dataclasses import dataclass
from datetime import date

from app.models.user import User
from app.schemas.calendar_entry import CalendarEntryAssign


@dataclass(frozen=True, slots=True)
class AssignCalendarEntryCommand:
    """Assign a saved outfit to one day for the authenticated user."""

    user: User
    entry_date: date
    payload: CalendarEntryAssign


@dataclass(frozen=True, slots=True)
class ClearCalendarEntryCommand:
    """Remove the outfit assigned to one day."""

    user: User
    entry_date: date
