"""Category data access layer."""

from uuid import UUID

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.clothing_item import ClothingItem


class CategoryRepository:
    """Repository for category lookup operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, category_id: UUID) -> Category | None:
        """Return a category by primary key."""
        return self._session.get(Category, category_id)

    def list_accessible_by_user(self, user_id: UUID) -> list[Category]:
        """Return system and user-owned categories visible to a user."""
        statement = (
            select(Category)
            .where(self._accessible_to_user(user_id))
            .order_by(Category.sort_order.asc(), Category.name.asc())
        )
        return list(self._session.scalars(statement).all())

    def get_accessible_by_id(self, category_id: UUID, user_id: UUID) -> Category | None:
        """Return a category if it is system-defined or owned by the user."""
        statement = select(Category).where(
            Category.id == category_id,
            self._accessible_to_user(user_id),
        )
        return self._session.scalar(statement)

    def get_by_slug(self, slug: str) -> Category | None:
        """Return a category by its unique slug."""
        statement = select(Category).where(Category.slug == slug)
        return self._session.scalar(statement)

    def exists_by_slug(self, slug: str) -> bool:
        """Return True when a category slug is already in use."""
        statement = (
            select(func.count())
            .select_from(Category)
            .where(Category.slug == slug)
        )
        return bool(self._session.scalar(statement))

    def get_by_name(self, name: str) -> Category | None:
        """Return a category by exact name."""
        statement = select(Category).where(Category.name == name)
        return self._session.scalar(statement)

    def create(self, user_id: UUID, category_data: dict[str, object]) -> Category:
        """Persist a new user-owned category."""
        category = Category(user_id=user_id, is_system=False, **category_data)
        self._session.add(category)
        self._session.commit()
        self._session.refresh(category)
        return category

    def update(self, category: Category, updates: dict[str, object]) -> Category:
        """Apply updates to an existing category."""
        for field_name, value in updates.items():
            setattr(category, field_name, value)
        self._session.commit()
        self._session.refresh(category)
        return category

    def count_clothing_items(self, category_id: UUID) -> int:
        """Return the number of clothing items assigned to a category."""
        statement = (
            select(func.count())
            .select_from(ClothingItem)
            .where(ClothingItem.category_id == category_id)
        )
        return int(self._session.scalar(statement) or 0)

    def delete(self, category: Category) -> None:
        """Delete a category."""
        self._session.delete(category)
        self._session.commit()

    @staticmethod
    def _accessible_to_user(user_id: UUID) -> ColumnElement[bool]:
        return or_(
            Category.is_system == True,  # noqa: E712
            Category.user_id == user_id,
            Category.user_id.is_(None),
        )
