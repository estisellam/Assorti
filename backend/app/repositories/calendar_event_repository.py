"""Calendar event data access layer."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.calendar_event import CalendarEvent


class CalendarEventRepository:
    """Repository for calendar event persistence operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_by_user(
        self,
        user_id: UUID,
        *,
        upcoming_only: bool = False,
        limit: int | None = None,
    ) -> list[CalendarEvent]:
        """Return calendar events owned by a user."""
        statement = (
            select(CalendarEvent)
            .options(joinedload(CalendarEvent.outfit))
            .where(CalendarEvent.user_id == user_id)
        )
        if upcoming_only:
            now = datetime.now(timezone.utc)
            start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0)
            statement = statement.where(
                or_(
                    CalendarEvent.starts_at >= now,
                    CalendarEvent.all_day.is_(True)
                    & (CalendarEvent.starts_at >= start_of_today),
                )
            )
        statement = statement.order_by(CalendarEvent.starts_at.asc())
        if limit is not None:
            statement = statement.limit(limit)
        return list(self._session.scalars(statement).unique().all())

    def count_by_user(self, user_id: UUID, *, upcoming_only: bool = False) -> int:
        """Return the number of calendar events for a user."""
        statement = (
            select(func.count())
            .select_from(CalendarEvent)
            .where(CalendarEvent.user_id == user_id)
        )
        if upcoming_only:
            now = datetime.now(timezone.utc)
            start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0)
            statement = statement.where(
                or_(
                    CalendarEvent.starts_at >= now,
                    CalendarEvent.all_day.is_(True)
                    & (CalendarEvent.starts_at >= start_of_today),
                )
            )
        return int(self._session.scalar(statement) or 0)

    def list_by_user_between(
        self,
        user_id: UUID,
        *,
        start: datetime,
        end: datetime,
    ) -> list[CalendarEvent]:
        """Return events owned by the user whose start falls in [start, end)."""
        statement = (
            select(CalendarEvent)
            .options(joinedload(CalendarEvent.outfit))
            .where(
                CalendarEvent.user_id == user_id,
                CalendarEvent.starts_at >= start,
                CalendarEvent.starts_at < end,
            )
            .order_by(CalendarEvent.starts_at.asc())
        )
        return list(self._session.scalars(statement).unique().all())

    def get_by_id_and_user(
        self,
        event_id: UUID,
        user_id: UUID,
    ) -> CalendarEvent | None:
        """Return a calendar event owned by the given user."""
        statement = (
            select(CalendarEvent)
            .options(joinedload(CalendarEvent.outfit))
            .where(CalendarEvent.id == event_id, CalendarEvent.user_id == user_id)
        )
        return self._session.scalar(statement)

    def create(self, user_id: UUID, event_data: dict[str, object]) -> CalendarEvent:
        """Persist a new calendar event."""
        event = CalendarEvent(user_id=user_id, **event_data)
        self._session.add(event)
        self._session.commit()
        self._session.refresh(event)
        return self._reload(event.id, user_id)

    def update(self, event: CalendarEvent, updates: dict[str, object]) -> CalendarEvent:
        """Apply updates to an existing calendar event."""
        for field_name, value in updates.items():
            setattr(event, field_name, value)
        self._session.commit()
        self._session.refresh(event)
        return self._reload(event.id, event.user_id)

    def delete(self, event: CalendarEvent) -> None:
        """Delete a calendar event."""
        self._session.delete(event)
        self._session.commit()

    def _reload(self, event_id: UUID, user_id: UUID) -> CalendarEvent:
        event = self.get_by_id_and_user(event_id, user_id)
        if event is None:
            raise RuntimeError("Calendar event could not be reloaded.")
        return event
