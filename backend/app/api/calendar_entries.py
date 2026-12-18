"""Calendar day assignment API."""

from datetime import date
from typing import Annotated

from app.core.dependencies import (
    CurrentUser,
    get_command_dispatcher,
    get_query_dispatcher,
    require_terms_accepted,
)
from app.cqrs.commands.calendar_entry import (
    AssignCalendarEntryCommand,
    ClearCalendarEntryCommand,
)
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.calendar_entry import GetCalendarEntriesQuery
from app.schemas.calendar_entry import (
    CalendarEntryAssign,
    CalendarEntryListResponse,
    CalendarEntryResponse,
)
from fastapi import APIRouter, Depends, Query, status

router = APIRouter(
    prefix="/calendar-entries",
    tags=["calendar-entries"],
    dependencies=[Depends(require_terms_accepted)],
)


@router.get(
    "",
    response_model=CalendarEntryListResponse,
    summary="List outfit assignments for one month",
)
def list_calendar_entries(
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
    year: Annotated[int, Query(ge=2000, le=2100)],
    month: Annotated[int, Query(ge=1, le=12)],
) -> CalendarEntryListResponse:
    """Return the authenticated user's outfit for each planned day in the month."""
    return query_dispatcher.execute(
        GetCalendarEntriesQuery(user=current_user, year=year, month=month)
    )


@router.put(
    "/{entry_date}",
    response_model=CalendarEntryResponse,
    summary="Assign a saved outfit to a day",
)
def assign_calendar_entry(
    entry_date: date,
    payload: CalendarEntryAssign,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> CalendarEntryResponse:
    """Assign or replace the saved outfit planned for a day."""
    return command_dispatcher.execute(
        AssignCalendarEntryCommand(
            user=current_user,
            entry_date=entry_date,
            payload=payload,
        )
    )


@router.delete(
    "/{entry_date}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Clear the outfit assigned to a day",
)
def clear_calendar_entry(
    entry_date: date,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> None:
    """Remove the outfit planned for a day."""
    command_dispatcher.execute(
        ClearCalendarEntryCommand(user=current_user, entry_date=entry_date)
    )
