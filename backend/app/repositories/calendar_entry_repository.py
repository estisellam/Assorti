"""Calendar day assignment data access."""

from datetime import date
from uuid import UUID

from app.models.calendar_entry import CalendarEntry
from app.models.outfit import Outfit
from app.models.outfit_item import OutfitItem
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload


class CalendarEntryRepository:
    """Persistence for one outfit per user per day."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_month(self, user_id: UUID, year: int, month: int) -> list[CalendarEntry]:
        """Return assignments whose date falls in the given month."""
        start = date(year, month, 1)
        end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
        statement = (
            select(CalendarEntry)
            .options(self._outfit_load())
            .where(
                CalendarEntry.user_id == user_id,
                CalendarEntry.entry_date >= start,
                CalendarEntry.entry_date < end,
            )
            .order_by(CalendarEntry.entry_date)
        )
        return list(self._session.scalars(statement).unique())

    def get_by_user_and_date(self, user_id: UUID, entry_date: date) -> CalendarEntry | None:
        """Return the assignment for one day, if the user has one."""
        statement = (
            select(CalendarEntry)
            .options(self._outfit_load())
            .where(
                CalendarEntry.user_id == user_id,
                CalendarEntry.entry_date == entry_date,
            )
        )
        return self._session.scalars(statement).unique().one_or_none()

    def save(self, user_id: UUID, entry_date: date, outfit: Outfit) -> CalendarEntry:
        """Create or replace the outfit assigned to a day."""
        entry = self.get_by_user_and_date(user_id, entry_date)
        if entry is None:
            entry = CalendarEntry(
                user_id=user_id,
                entry_date=entry_date,
                outfit_id=outfit.id,
            )
            entry.outfit = outfit
            self._session.add(entry)
        else:
            entry.outfit_id = outfit.id
            entry.outfit = outfit
        self._session.commit()
        self._session.refresh(entry)
        return entry

    def delete(self, entry: CalendarEntry) -> None:
        """Remove a day assignment."""
        self._session.delete(entry)
        self._session.commit()

    @staticmethod
    def _outfit_load() -> object:
        return (
            joinedload(CalendarEntry.outfit)
            .joinedload(Outfit.outfit_items)
            .joinedload(OutfitItem.clothing_item)
        )
