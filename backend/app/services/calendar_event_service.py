"""Calendar event business logic."""

from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID

from app.core.exceptions import CalendarEventNotFoundError, OutfitNotFoundError
from app.models.calendar_event import CalendarEvent
from app.models.user import User
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.repositories.outfit_repository import OutfitRepository
from app.schemas.calendar_event import (
    CalendarEventCreate,
    CalendarEventListResponse,
    CalendarEventResponse,
    CalendarEventUpdate,
)

_ENGLISH_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_ENGLISH_MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


class CalendarEventService:
    """Service for calendar event CRUD and outfit linking."""

    def __init__(
        self,
        calendar_event_repository: CalendarEventRepository,
        outfit_repository: OutfitRepository,
    ) -> None:
        self._calendar_event_repository = calendar_event_repository
        self._outfit_repository = outfit_repository

    def list_events(
        self,
        user: User,
        *,
        upcoming_only: bool = False,
        limit: int | None = None,
    ) -> CalendarEventListResponse:
        """Return calendar events for the authenticated user."""
        events = self._calendar_event_repository.list_by_user(
            user.id,
            upcoming_only=upcoming_only,
            limit=limit,
        )
        total = self._calendar_event_repository.count_by_user(
            user.id,
            upcoming_only=upcoming_only,
        )
        return CalendarEventListResponse(
            items=[self._to_response(event) for event in events],
            total=total,
        )

    def get_events_for_date_range(
        self,
        user: User,
        target_date: date,
        *,
        tz: timezone = timezone.utc,
    ) -> list[CalendarEventResponse]:
        """Return all calendar events that start on the given day in tz."""
        return self.list_events_for_day(user, target_date, tz=tz)

    def list_events_for_day(
        self,
        user: User,
        day: date,
        *,
        tz: timezone = timezone.utc,
    ) -> list[CalendarEventResponse]:
        """Return events that start on the given calendar day in tz."""
        start = datetime.combine(day, time.min, tzinfo=tz)
        end = start + timedelta(days=1)
        events = self._calendar_event_repository.list_by_user_between(
            user.id,
            start=start,
            end=end,
        )
        return [self._to_response(event) for event in events]

    def get_event(self, user: User, event_id: UUID) -> CalendarEventResponse:
        """Return a single calendar event owned by the user."""
        event = self._get_owned_event(user.id, event_id)
        return self._to_response(event)

    def create_event(
        self,
        user: User,
        payload: CalendarEventCreate,
    ) -> CalendarEventResponse:
        """Create a calendar event for the authenticated user."""
        event_data = payload.model_dump()
        if payload.outfit_id is not None:
            self._validate_outfit_link(user.id, payload.outfit_id)
        event = self._calendar_event_repository.create(user.id, event_data)
        return self._to_response(event)

    def update_event(
        self,
        user: User,
        event_id: UUID,
        payload: CalendarEventUpdate,
    ) -> CalendarEventResponse:
        """Update a calendar event owned by the authenticated user."""
        event = self._get_owned_event(user.id, event_id)
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return self._to_response(event)

        if "title" in updates and updates["title"] is not None:
            updates["title"] = str(updates["title"]).strip()
        if "occasion" in updates and updates["occasion"] is not None:
            updates["occasion"] = str(updates["occasion"]).strip()

        if "outfit_id" in updates and updates["outfit_id"] is not None:
            self._validate_outfit_link(user.id, updates["outfit_id"])

        updated = self._calendar_event_repository.update(event, updates)
        return self._to_response(updated)

    def delete_event(self, user: User, event_id: UUID) -> None:
        """Delete a calendar event owned by the authenticated user."""
        event = self._get_owned_event(user.id, event_id)
        self._calendar_event_repository.delete(event)

    def _get_owned_event(self, user_id: UUID, event_id: UUID) -> CalendarEvent:
        event = self._calendar_event_repository.get_by_id_and_user(event_id, user_id)
        if event is None:
            raise CalendarEventNotFoundError()
        return event

    def _validate_outfit_link(self, user_id: UUID, outfit_id: UUID) -> None:
        outfit = self._outfit_repository.get_by_id_and_user(outfit_id, user_id)
        if outfit is None:
            raise OutfitNotFoundError()

    def _to_response(self, event: CalendarEvent) -> CalendarEventResponse:
        linked_outfit_name = event.outfit.name if event.outfit is not None else None
        return CalendarEventResponse(
            id=event.id,
            title=event.title,
            starts_at=event.starts_at,
            all_day=event.all_day,
            occasion=event.occasion,
            location=event.location,
            dress_code=event.dress_code,
            notes=event.notes,
            outfit_id=event.outfit_id,
            linked_outfit_name=linked_outfit_name,
            date_label=self._format_date_label(event.starts_at, event.all_day),
            created_at=event.created_at,
            updated_at=event.updated_at,
        )

    @staticmethod
    def _format_date_label(starts_at: datetime, all_day: bool) -> str:
        weekday = _ENGLISH_WEEKDAYS[starts_at.weekday()]
        month = _ENGLISH_MONTHS[starts_at.month - 1]
        day = starts_at.day
        if all_day:
            return f"{weekday}, {month} {day}"

        hour = starts_at.hour % 12 or 12
        minute = starts_at.minute
        suffix = "AM" if starts_at.hour < 12 else "PM"
        return f"{weekday}, {month} {day} · {hour}:{minute:02d} {suffix}"
