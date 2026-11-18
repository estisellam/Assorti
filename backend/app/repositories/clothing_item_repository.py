"""Clothing item data access layer."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.clothing_item import ClothingItem
from app.models.category import Category
from app.schemas.clothing_item import ClothingItemSort


@dataclass(frozen=True)
class CategoryCountRecord:
    """Category count aggregate for wardrobe analysis."""

    category: str
    count: int


@dataclass(frozen=True)
class ColorCountRecord:
    """Color count aggregate for wardrobe analysis."""

    color: str
    count: int


@dataclass(frozen=True)
class SeasonCountRecord:
    """Season count aggregate for wardrobe analysis."""

    season: str
    count: int


@dataclass(frozen=True)
class ClothingItemFilters:
    """Filter criteria for clothing item queries."""

    category_id: UUID | None = None
    color: str | None = None
    season: str | None = None
    occasion: str | None = None
    favorites_only: bool | None = None


class ClothingItemRepository:
    """Repository for clothing item persistence operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_by_user(
        self,
        user_id: UUID,
        filters: ClothingItemFilters,
        sort: ClothingItemSort,
    ) -> list[ClothingItem]:
        """Return clothing items owned by a user with optional filters and sorting."""
        statement = (
            select(ClothingItem)
            .options(joinedload(ClothingItem.category))
            .where(ClothingItem.user_id == user_id)
        )
        statement = self._apply_filters(statement, filters)
        statement = self._apply_sort(statement, sort)
        return list(self._session.scalars(statement).unique().all())

    def count_by_user(self, user_id: UUID, filters: ClothingItemFilters) -> int:
        """Return the number of clothing items matching the filter criteria."""
        statement = (
            select(func.count())
            .select_from(ClothingItem)
            .where(ClothingItem.user_id == user_id)
        )
        statement = self._apply_filters(statement, filters)
        return int(self._session.scalar(statement) or 0)

    def get_by_id_and_user(self, item_id: UUID, user_id: UUID) -> ClothingItem | None:
        """Return a clothing item owned by the given user."""
        statement = (
            select(ClothingItem)
            .options(joinedload(ClothingItem.category))
            .where(
                ClothingItem.id == item_id,
                ClothingItem.user_id == user_id,
            )
        )
        return self._session.scalar(statement)

    def list_all_by_user(self, user_id: UUID) -> list[ClothingItem]:
        """Return every clothing item owned by the user for engine indexing."""
        statement = (
            select(ClothingItem)
            .options(joinedload(ClothingItem.category))
            .where(ClothingItem.user_id == user_id)
            .order_by(
                ClothingItem.is_favorite.desc(),
                ClothingItem.created_at.desc(),
                ClothingItem.id.asc(),
            )
        )
        return list(self._session.scalars(statement).unique().all())

    def list_context_items_by_user(
        self,
        user_id: UUID,
        *,
        limit: int,
        season: str | None = None,
        occasion: str | None = None,
        favorites_only: bool | None = None,
    ) -> list[ClothingItem]:
        """Return a bounded clothing item set for AI context assembly."""
        filters = ClothingItemFilters(
            season=season,
            occasion=occasion,
            favorites_only=favorites_only,
        )
        statement = (
            select(ClothingItem)
            .options(joinedload(ClothingItem.category))
            .where(ClothingItem.user_id == user_id)
        )
        statement = self._apply_filters(statement, filters)
        statement = statement.order_by(
            ClothingItem.is_favorite.desc(),
            ClothingItem.created_at.desc(),
            ClothingItem.id.asc(),
        ).limit(limit)
        return list(self._session.scalars(statement).unique().all())

    def list_favorite_items_by_user(self, user_id: UUID, *, limit: int) -> list[ClothingItem]:
        """Return favorite clothing items owned by the user."""
        return self.list_context_items_by_user(
            user_id,
            limit=limit,
            favorites_only=True,
        )

    def list_recent_items_by_user(self, user_id: UUID, *, limit: int) -> list[ClothingItem]:
        """Return recently added clothing items owned by the user."""
        statement = (
            select(ClothingItem)
            .options(joinedload(ClothingItem.category))
            .where(ClothingItem.user_id == user_id)
            .order_by(ClothingItem.created_at.desc(), ClothingItem.id.asc())
            .limit(limit)
        )
        return list(self._session.scalars(statement).unique().all())

    def count_favorites_by_user(self, user_id: UUID) -> int:
        """Return the number of favorite clothing items for the user."""
        return self.count_by_user(
            user_id,
            ClothingItemFilters(favorites_only=True),
        )

    def get_category_counts_by_user(self, user_id: UUID) -> list[CategoryCountRecord]:
        """Return category counts for a user's wardrobe."""
        statement = (
            select(Category.name, func.count(ClothingItem.id))
            .join(Category, ClothingItem.category_id == Category.id)
            .where(ClothingItem.user_id == user_id)
            .group_by(Category.name)
            .order_by(func.count(ClothingItem.id).desc(), Category.name.asc())
        )
        rows = self._session.execute(statement).all()
        return [
            CategoryCountRecord(category=str(name), count=int(count))
            for name, count in rows
        ]

    def get_color_counts_by_user(self, user_id: UUID) -> list[ColorCountRecord]:
        """Return color counts for a user's wardrobe."""
        statement = (
            select(ClothingItem.color, func.count(ClothingItem.id))
            .where(
                ClothingItem.user_id == user_id,
                ClothingItem.color.is_not(None),
                ClothingItem.color != "",
            )
            .group_by(ClothingItem.color)
            .order_by(func.count(ClothingItem.id).desc(), ClothingItem.color.asc())
        )
        rows = self._session.execute(statement).all()
        return [
            ColorCountRecord(color=str(color), count=int(count))
            for color, count in rows
        ]

    def get_version_stats(self, user_id: UUID) -> tuple[int, str]:
        """Return item count and a revision token for cache invalidation."""
        count = self.count_by_user(user_id, ClothingItemFilters())
        revision = self._session.scalar(
            select(func.max(ClothingItem.updated_at)).where(ClothingItem.user_id == user_id)
        )
        return count, revision.isoformat() if revision is not None else ""

    def get_season_counts_by_user(self, user_id: UUID) -> list[SeasonCountRecord]:
        """Return season counts for a user's wardrobe."""
        statement = (
            select(ClothingItem.season, func.count(ClothingItem.id))
            .where(
                ClothingItem.user_id == user_id,
                ClothingItem.season.is_not(None),
                ClothingItem.season != "",
            )
            .group_by(ClothingItem.season)
            .order_by(func.count(ClothingItem.id).desc(), ClothingItem.season.asc())
        )
        rows = self._session.execute(statement).all()
        return [
            SeasonCountRecord(season=str(season), count=int(count))
            for season, count in rows
        ]

    def create(self, user_id: UUID, item_data: dict[str, object]) -> ClothingItem:
        """Persist a new clothing item."""
        item = ClothingItem(user_id=user_id, **item_data)
        self._session.add(item)
        self._session.commit()
        self._session.refresh(item)
        return self._reload_with_category(item.id, user_id)

    def update(self, item: ClothingItem, updates: dict[str, object]) -> ClothingItem:
        """Apply updates to an existing clothing item."""
        for field_name, value in updates.items():
            setattr(item, field_name, value)
        self._session.commit()
        self._session.refresh(item)
        reloaded = self.get_by_id_and_user(item.id, item.user_id)
        if reloaded is None:
            raise RuntimeError("Updated clothing item could not be reloaded.")
        return reloaded

    def delete(self, item: ClothingItem) -> None:
        """Delete a clothing item."""
        self._session.delete(item)
        self._session.commit()

    def _reload_with_category(self, item_id: UUID, user_id: UUID) -> ClothingItem:
        item = self.get_by_id_and_user(item_id, user_id)
        if item is None:
            raise RuntimeError("Created clothing item could not be reloaded.")
        return item

    @staticmethod
    def _apply_filters(
        statement: Select[tuple[ClothingItem]] | Select[tuple[int]],
        filters: ClothingItemFilters,
    ) -> Select[tuple[ClothingItem]] | Select[tuple[int]]:
        if filters.category_id is not None:
            statement = statement.where(ClothingItem.category_id == filters.category_id)
        if filters.color is not None:
            color_aliases = ClothingItemRepository._color_filter_values(filters.color)
            statement = statement.where(ClothingItem.color.in_(color_aliases))
        if filters.season is not None:
            statement = statement.where(ClothingItem.season == filters.season)
        if filters.occasion is not None:
            statement = statement.where(ClothingItem.occasion == filters.occasion)
        if filters.favorites_only:
            statement = statement.where(ClothingItem.is_favorite == True)  # noqa: E712
        return statement

    @staticmethod
    def _color_filter_values(color: str) -> tuple[str, ...]:
        """Return stored wardrobe color values that match a filter selection."""
        aliases = {
            "Multicolor": ("Multicolor", "Multi-color", "Multi color"),
            "Gray": ("Gray", "Grey"),
            "Light Blue": ("Light Blue", "Light blue"),
            "Sage Green": ("Sage Green", "Sage green"),
        }
        return aliases.get(color, (color,))

    @staticmethod
    def _apply_sort(
        statement: Select[tuple[ClothingItem]],
        sort: ClothingItemSort,
    ) -> Select[tuple[ClothingItem]]:
        if sort == ClothingItemSort.OLDEST:
            return statement.order_by(ClothingItem.created_at.asc())
        if sort == ClothingItemSort.ALPHABETICAL:
            return statement.order_by(ClothingItem.name.asc())
        return statement.order_by(ClothingItem.created_at.desc())
