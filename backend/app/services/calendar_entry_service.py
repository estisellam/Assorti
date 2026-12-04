"""Business logic for assigning a saved outfit to a calendar day."""

from datetime import date

from app.core.exceptions import CalendarEntryNotFoundError, OutfitNotFoundError
from app.models.calendar_entry import CalendarEntry
from app.models.outfit import Outfit
from app.models.user import User
from app.repositories.calendar_entry_repository import CalendarEntryRepository
from app.repositories.outfit_repository import OutfitRepository
from app.schemas.calendar_entry import (
    CalendarEntryAssign,
    CalendarEntryListResponse,
    CalendarEntryResponse,
)


class CalendarEntryService:
    """Assign, replace, list, and clear day-level outfit plans."""

    def __init__(
        self,
        calendar_entry_repository: CalendarEntryRepository,
        outfit_repository: OutfitRepository,
    ) -> None:
        self._calendar_entry_repository = calendar_entry_repository
        self._outfit_repository = outfit_repository

    def list_month(self, user: User, year: int, month: int) -> CalendarEntryListResponse:
        """Return the authenticated user's assignments for one month."""
        entries = self._calendar_entry_repository.list_for_month(user.id, year, month)
        items = [self._to_response(entry) for entry in entries]
        return CalendarEntryListResponse(items=items, total=len(items))

    def assign(
        self,
        user: User,
        entry_date: date,
        payload: CalendarEntryAssign,
    ) -> CalendarEntryResponse:
        """Assign one of the user's saved outfits to a day, replacing any previous one."""
        outfit = self._outfit_repository.get_by_id_and_user(payload.outfit_id, user.id)
        if outfit is None:
            raise OutfitNotFoundError()
        entry = self._calendar_entry_repository.save(user.id, entry_date, outfit)
        return self._to_response(entry)

    def clear(self, user: User, entry_date: date) -> None:
        """Remove the outfit assigned to a day."""
        entry = self._calendar_entry_repository.get_by_user_and_date(user.id, entry_date)
        if entry is None:
            raise CalendarEntryNotFoundError()
        self._calendar_entry_repository.delete(entry)

    def _to_response(self, entry: CalendarEntry) -> CalendarEntryResponse:
        outfit = entry.outfit
        return CalendarEntryResponse(
            id=entry.id,
            date=entry.entry_date,
            outfit_id=entry.outfit_id,
            outfit_name=outfit.name,
            thumbnail_path=self._thumbnail(outfit),
        )

    @staticmethod
    def _thumbnail(outfit: Outfit) -> str | None:
        if outfit.image_path:
            return outfit.image_path
        for link in outfit.outfit_items:
            item = link.clothing_item
            if item is not None and item.image_path:
                return item.image_path
        return None
