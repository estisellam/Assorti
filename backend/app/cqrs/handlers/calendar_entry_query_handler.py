"""Calendar day assignment query handlers."""

from app.cqrs.queries.calendar_entry import GetCalendarEntriesQuery
from app.schemas.calendar_entry import CalendarEntryListResponse
from app.services.calendar_entry_service import CalendarEntryService


class GetCalendarEntriesQueryHandler:
    """Handle GetCalendarEntriesQuery via the calendar entry service."""

    def __init__(self, calendar_entry_service: CalendarEntryService) -> None:
        self._calendar_entry_service = calendar_entry_service

    def handle(self, query: GetCalendarEntriesQuery) -> CalendarEntryListResponse:
        """Return assignments for the requested month."""
        return self._calendar_entry_service.list_month(query.user, query.year, query.month)
