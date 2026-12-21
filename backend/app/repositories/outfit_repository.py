"""Outfit data access layer."""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.calendar_entry import CalendarEntry
from app.models.clothing_item import ClothingItem
from app.models.outfit import Outfit
from app.models.outfit_item import OutfitItem
from app.schemas.outfit import OutfitSort


@dataclass(frozen=True)
class OutfitFilters:
    """Filter criteria for outfit queries."""

    season: str | None = None
    occasion: str | None = None
    favorites_only: bool | None = None


class OutfitRepository:
    """Repository for outfit persistence operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_by_user(
        self,
        user_id: UUID,
        filters: OutfitFilters,
        sort: OutfitSort,
    ) -> list[Outfit]:
        """Return outfits owned by a user with optional filters and sorting."""
        statement = (
            select(Outfit)
            .options(self._items_load_option())
            .where(Outfit.user_id == user_id)
        )
        statement = self._apply_filters(statement, filters)
        statement = self._apply_sort(statement, sort)
        return list(self._session.scalars(statement).unique().all())

    def count_by_user(self, user_id: UUID, filters: OutfitFilters) -> int:
        """Return the number of outfits matching the filter criteria."""
        statement = (
            select(func.count())
            .select_from(Outfit)
            .where(Outfit.user_id == user_id)
        )
        statement = self._apply_filters(statement, filters)
        return int(self._session.scalar(statement) or 0)

    def get_by_id_and_user(self, outfit_id: UUID, user_id: UUID) -> Outfit | None:
        """Return an outfit owned by the given user."""
        statement = (
            select(Outfit)
            .options(self._items_load_option())
            .where(Outfit.id == outfit_id, Outfit.user_id == user_id)
        )
        return self._session.scalar(statement)

    def list_context_outfits_by_user(
        self,
        user_id: UUID,
        *,
        limit: int,
        favorites_only: bool | None = None,
    ) -> list[Outfit]:
        """Return a bounded outfit set for AI context assembly."""
        filters = OutfitFilters(favorites_only=favorites_only)
        statement = (
            select(Outfit)
            .options(self._items_load_option())
            .where(Outfit.user_id == user_id)
        )
        statement = self._apply_filters(statement, filters)
        statement = statement.order_by(
            Outfit.is_favorite.desc(),
            Outfit.created_at.desc(),
            Outfit.id.asc(),
        ).limit(limit)
        return list(self._session.scalars(statement).unique().all())

    def list_recent_item_sets(
        self,
        user_id: UUID,
        *,
        since: datetime,
        limit: int = 12,
    ) -> list[tuple[datetime, list[UUID]]]:
        """Return garment-id sets of looks created or scheduled since `since`, oldest first.

        Covers outfits saved in any conversation and outfits planned on the calendar,
        so recommendations can avoid repeating recent days across conversations.
        """
        found: dict[UUID, tuple[datetime, list[UUID]]] = {}
        created = self._session.scalars(
            select(Outfit)
            .options(self._items_load_option())
            .where(Outfit.user_id == user_id, Outfit.created_at >= since)
            .order_by(Outfit.created_at.desc())
            .limit(limit)
        ).unique()
        for outfit in created:
            found[outfit.id] = (outfit.created_at, [link.clothing_item_id for link in outfit.outfit_items])
        entries = self._session.execute(
            select(CalendarEntry.entry_date, Outfit)
            .join(Outfit, Outfit.id == CalendarEntry.outfit_id)
            .options(self._items_load_option())
            .where(
                CalendarEntry.user_id == user_id,
                CalendarEntry.entry_date >= since.date(),
                CalendarEntry.entry_date <= date.today(),
            )
            .order_by(CalendarEntry.entry_date.desc())
            .limit(limit)
        ).unique()
        for entry_date, outfit in entries:
            when = datetime.combine(entry_date, datetime.min.time(), tzinfo=since.tzinfo)
            found[outfit.id] = (when, [link.clothing_item_id for link in outfit.outfit_items])
        ordered = sorted(found.values(), key=lambda row: row[0].replace(tzinfo=None))
        return [row for row in ordered if row[1]][-limit:]

    def create(self, user_id: UUID, outfit_data: dict[str, object]) -> Outfit:
        """Persist a new outfit."""
        outfit = Outfit(user_id=user_id, **outfit_data)
        self._session.add(outfit)
        self._session.commit()
        self._session.refresh(outfit)
        return self._reload(outfit.id, user_id)

    def update(self, outfit: Outfit, updates: dict[str, object]) -> Outfit:
        """Apply updates to an existing outfit."""
        for field_name, value in updates.items():
            setattr(outfit, field_name, value)
        self._session.commit()
        self._session.refresh(outfit)
        return self._reload(outfit.id, outfit.user_id)

    def delete(self, outfit: Outfit) -> None:
        """Delete an outfit and its item associations."""
        self._session.delete(outfit)
        self._session.commit()

    def get_item_link(
        self,
        outfit_id: UUID,
        clothing_item_id: UUID,
    ) -> OutfitItem | None:
        """Return an outfit-clothing-item link."""
        statement = select(OutfitItem).where(
            OutfitItem.outfit_id == outfit_id,
            OutfitItem.clothing_item_id == clothing_item_id,
        )
        return self._session.scalar(statement)

    def add_item(self, outfit_id: UUID, clothing_item_id: UUID) -> None:
        """Add a clothing item association to an outfit."""
        link = OutfitItem(outfit_id=outfit_id, clothing_item_id=clothing_item_id)
        self._session.add(link)
        self._session.commit()

    def remove_item(self, link: OutfitItem) -> None:
        """Remove a clothing item association from an outfit."""
        self._session.delete(link)
        self._session.commit()

    def get_version_stats(self, user_id: UUID) -> tuple[int, str]:
        """Return outfit count and a revision token for cache invalidation."""
        count = self.count_by_user(user_id, OutfitFilters())
        revision = self._session.scalar(
            select(func.max(Outfit.updated_at)).where(Outfit.user_id == user_id)
        )
        return count, revision.isoformat() if revision is not None else ""

    def _reload(self, outfit_id: UUID, user_id: UUID) -> Outfit:
        outfit = self.get_by_id_and_user(outfit_id, user_id)
        if outfit is None:
            raise RuntimeError("Outfit could not be reloaded.")
        return outfit

    @staticmethod
    def _items_load_option() -> object:
        return (
            joinedload(Outfit.outfit_items)
            .joinedload(OutfitItem.clothing_item)
            .joinedload(ClothingItem.category)
        )

    @staticmethod
    def _apply_filters(
        statement: Select[tuple[Outfit]] | Select[tuple[int]],
        filters: OutfitFilters,
    ) -> Select[tuple[Outfit]] | Select[tuple[int]]:
        if filters.season is not None:
            statement = statement.where(Outfit.season == filters.season)
        if filters.occasion is not None:
            statement = statement.where(Outfit.occasion == filters.occasion)
        if filters.favorites_only:
            statement = statement.where(Outfit.is_favorite == True)  # noqa: E712
        return statement

    @staticmethod
    def _apply_sort(
        statement: Select[tuple[Outfit]],
        sort: OutfitSort,
    ) -> Select[tuple[Outfit]]:
        if sort == OutfitSort.OLDEST:
            return statement.order_by(Outfit.created_at.asc())
        if sort == OutfitSort.ALPHABETICAL:
            return statement.order_by(Outfit.name.asc())
        return statement.order_by(Outfit.created_at.desc())
