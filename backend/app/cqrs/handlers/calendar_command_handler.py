"""Calendar command handlers delegating to CalendarEventService."""

from app.cqrs.commands.calendar import (
    CreateCalendarEventCommand,
    DeleteCalendarEventCommand,
    UpdateCalendarEventCommand,
)
from app.schemas.calendar_event import CalendarEventResponse
from app.services.calendar_event_service import CalendarEventService


class CreateCalendarEventCommandHandler:
    """Handle CreateCalendarEventCommand via the calendar event service."""

    def __init__(self, calendar_event_service: CalendarEventService) -> None:
        self._calendar_event_service = calendar_event_service

    def handle(self, command: CreateCalendarEventCommand) -> CalendarEventResponse:
        """Create a calendar event."""
        return self._calendar_event_service.create_event(command.user, command.payload)


class UpdateCalendarEventCommandHandler:
    """Handle UpdateCalendarEventCommand via the calendar event service."""

    def __init__(self, calendar_event_service: CalendarEventService) -> None:
        self._calendar_event_service = calendar_event_service

    def handle(self, command: UpdateCalendarEventCommand) -> CalendarEventResponse:
        """Update a calendar event."""
        return self._calendar_event_service.update_event(
            command.user,
            command.event_id,
            command.payload,
        )


class DeleteCalendarEventCommandHandler:
    """Handle DeleteCalendarEventCommand via the calendar event service."""

    def __init__(self, calendar_event_service: CalendarEventService) -> None:
        self._calendar_event_service = calendar_event_service

    def handle(self, command: DeleteCalendarEventCommand) -> None:
        """Delete a calendar event."""
        self._calendar_event_service.delete_event(command.user, command.event_id)
