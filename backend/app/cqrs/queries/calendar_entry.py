"""Calendar day assignment read-side queries."""

from dataclasses import dataclass

from app.models.user import User


@dataclass(frozen=True, slots=True)
class GetCalendarEntriesQuery:
    """Return day assignments for one month."""

    user: User
    year: int
    month: int
