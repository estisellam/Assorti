"""Calendar query handlers delegating to CalendarEventService."""

from app.cqrs.queries.calendar import GetCalendarEventQuery, GetCalendarEventsQuery
from app.schemas.calendar_event import CalendarEventListResponse, CalendarEventResponse
from app.services.calendar_event_service import CalendarEventService


class GetCalendarEventsQueryHandler:
    """Handle GetCalendarEventsQuery via the calendar event service."""

    def __init__(self, calendar_event_service: CalendarEventService) -> None:
        self._calendar_event_service = calendar_event_service

    def handle(self, query: GetCalendarEventsQuery) -> CalendarEventListResponse:
        """Return calendar events for the user."""
        return self._calendar_event_service.list_events(
            query.user,
            upcoming_only=query.upcoming_only,
            limit=query.limit,
        )


class GetCalendarEventQueryHandler:
    """Handle GetCalendarEventQuery via the calendar event service."""

    def __init__(self, calendar_event_service: CalendarEventService) -> None:
        self._calendar_event_service = calendar_event_service

    def handle(self, query: GetCalendarEventQuery) -> CalendarEventResponse:
        """Return a single calendar event."""
        return self._calendar_event_service.get_event(query.user, query.event_id)
