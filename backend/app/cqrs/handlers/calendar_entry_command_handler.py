"""Calendar day assignment command handlers."""

from app.cqrs.commands.calendar_entry import (
    AssignCalendarEntryCommand,
    ClearCalendarEntryCommand,
)
from app.schemas.calendar_entry import CalendarEntryResponse
from app.services.calendar_entry_service import CalendarEntryService


class AssignCalendarEntryCommandHandler:
    """Handle AssignCalendarEntryCommand via the calendar entry service."""

    def __init__(self, calendar_entry_service: CalendarEntryService) -> None:
        self._calendar_entry_service = calendar_entry_service

    def handle(self, command: AssignCalendarEntryCommand) -> CalendarEntryResponse:
        """Assign or replace the outfit for a day."""
        return self._calendar_entry_service.assign(
            command.user,
            command.entry_date,
            command.payload,
        )


class ClearCalendarEntryCommandHandler:
    """Handle ClearCalendarEntryCommand via the calendar entry service."""

    def __init__(self, calendar_entry_service: CalendarEntryService) -> None:
        self._calendar_entry_service = calendar_entry_service

    def handle(self, command: ClearCalendarEntryCommand) -> None:
        """Clear the outfit assigned to a day."""
        self._calendar_entry_service.clear(command.user, command.entry_date)
