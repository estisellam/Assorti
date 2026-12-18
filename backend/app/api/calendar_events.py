"""Calendar event API controllers (MVC Controller layer).

Routes validate HTTP input, dispatch CQRS commands/queries, and return
response schemas. Business logic remains in the service layer.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.core.dependencies import (
    CurrentUser,
    get_command_dispatcher,
    get_query_dispatcher,
    require_terms_accepted,
)
from app.cqrs.commands.calendar import (
    CreateCalendarEventCommand,
    DeleteCalendarEventCommand,
    UpdateCalendarEventCommand,
)
from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher
from app.cqrs.queries.calendar import GetCalendarEventQuery, GetCalendarEventsQuery
from app.schemas.calendar_event import (
    CalendarEventCreate,
    CalendarEventListResponse,
    CalendarEventResponse,
    CalendarEventUpdate,
)

router = APIRouter(
    prefix="/calendar-events",
    tags=["calendar-events"],
    dependencies=[Depends(require_terms_accepted)],
)


@router.get(
    "",
    response_model=CalendarEventListResponse,
    summary="List calendar events for the authenticated user",
)
def list_calendar_events(
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
    upcoming: Annotated[bool, Query()] = False,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
) -> CalendarEventListResponse:
    """Return calendar events with optional upcoming filter."""
    return query_dispatcher.execute(
        GetCalendarEventsQuery(
            user=current_user,
            upcoming_only=upcoming,
            limit=limit,
        )
    )


@router.get(
    "/{event_id}",
    response_model=CalendarEventResponse,
    summary="Get a calendar event by ID",
)
def get_calendar_event(
    event_id: UUID,
    current_user: CurrentUser,
    query_dispatcher: Annotated[QueryDispatcher, Depends(get_query_dispatcher)],
) -> CalendarEventResponse:
    """Return a single calendar event owned by the authenticated user."""
    return query_dispatcher.execute(
        GetCalendarEventQuery(user=current_user, event_id=event_id)
    )


@router.post(
    "",
    response_model=CalendarEventResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a calendar event",
)
def create_calendar_event(
    payload: CalendarEventCreate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> CalendarEventResponse:
    """Create a new calendar event for the authenticated user."""
    return command_dispatcher.execute(
        CreateCalendarEventCommand(user=current_user, payload=payload)
    )


@router.patch(
    "/{event_id}",
    response_model=CalendarEventResponse,
    summary="Update a calendar event",
)
def update_calendar_event(
    event_id: UUID,
    payload: CalendarEventUpdate,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> CalendarEventResponse:
    """Update a calendar event owned by the authenticated user."""
    return command_dispatcher.execute(
        UpdateCalendarEventCommand(
            user=current_user,
            event_id=event_id,
            payload=payload,
        )
    )


@router.delete(
    "/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a calendar event",
)
def delete_calendar_event(
    event_id: UUID,
    current_user: CurrentUser,
    command_dispatcher: Annotated[CommandDispatcher, Depends(get_command_dispatcher)],
) -> None:
    """Delete a calendar event owned by the authenticated user."""
    command_dispatcher.execute(
        DeleteCalendarEventCommand(user=current_user, event_id=event_id)
    )
