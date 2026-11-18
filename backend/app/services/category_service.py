"""Category business logic."""

import re
from uuid import UUID

from app.core.exceptions import (
    CategoryAlreadyExistsError,
    CategoryInUseError,
    CategoryNotFoundError,
    CategoryReadOnlyError,
)
from app.models.category import Category
from app.models.user import User
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import (
    CategoryCreate,
    CategoryListResponse,
    CategoryResponse,
    CategoryUpdate,
)


class CategoryService:
    """Service for category CRUD operations."""

    def __init__(self, category_repository: CategoryRepository) -> None:
        self._category_repository = category_repository

    def list_categories(self, user: User) -> CategoryListResponse:
        """Return categories visible to the authenticated user."""
        categories = self._category_repository.list_accessible_by_user(user.id)
        return CategoryListResponse(
            items=[self._to_response(category) for category in categories],
            total=len(categories),
        )

    def get_category(self, user: User, category_id: UUID) -> CategoryResponse:
        """Return a visible category."""
        category = self._get_accessible_category(user.id, category_id)
        return self._to_response(category)

    def create_category(self, user: User, payload: CategoryCreate) -> CategoryResponse:
        """Create a user-owned category."""
        name = payload.name.strip()
        self._ensure_name_available(name)
        slug = self._build_unique_slug(payload.slug or name)
        category = self._category_repository.create(
            user_id=user.id,
            category_data={
                "name": name,
                "slug": slug,
                "icon": payload.icon,
                "sort_order": payload.sort_order,
            },
        )
        return self._to_response(category)

    def update_category(
        self,
        user: User,
        category_id: UUID,
        payload: CategoryUpdate,
    ) -> CategoryResponse:
        """Update a user-owned category."""
        category = self._get_editable_category(user.id, category_id)
        updates = payload.model_dump(exclude_unset=True)

        if not updates:
            return self._to_response(category)

        if "name" in updates and updates["name"] is not None:
            updates["name"] = str(updates["name"]).strip()
            self._ensure_name_available(str(updates["name"]), category.id)

        if "slug" in updates and updates["slug"] is not None:
            requested_slug = self._slugify(str(updates["slug"]))
            if requested_slug != category.slug:
                updates["slug"] = self._build_unique_slug(requested_slug)

        updated_category = self._category_repository.update(category, updates)
        return self._to_response(updated_category)

    def delete_category(self, user: User, category_id: UUID) -> None:
        """Delete a user-owned category when it is not assigned to clothing items."""
        category = self._get_editable_category(user.id, category_id)
        if self._category_repository.count_clothing_items(category.id) > 0:
            raise CategoryInUseError()
        self._category_repository.delete(category)

    def _get_accessible_category(self, user_id: UUID, category_id: UUID) -> Category:
        category = self._category_repository.get_accessible_by_id(category_id, user_id)
        if category is None:
            raise CategoryNotFoundError()
        return category

    def _get_editable_category(self, user_id: UUID, category_id: UUID) -> Category:
        category = self._get_accessible_category(user_id, category_id)
        if category.is_system or category.user_id != user_id:
            raise CategoryReadOnlyError()
        return category

    def _build_unique_slug(self, value: str) -> str:
        base_slug = self._slugify(value)
        slug = base_slug
        suffix = 2
        while self._category_repository.exists_by_slug(slug):
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        return slug

    @staticmethod
    def _slugify(value: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
        return slug or "category"

    def _ensure_name_available(
        self,
        name: str,
        current_category_id: UUID | None = None,
    ) -> None:
        existing_category = self._category_repository.get_by_name(name)
        if existing_category is None:
            return
        if (
            current_category_id is not None
            and existing_category.id == current_category_id
        ):
            return
        raise CategoryAlreadyExistsError()

    @staticmethod
    def _to_response(category: Category) -> CategoryResponse:
        return CategoryResponse.model_validate(category)
