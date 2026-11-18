"""Category write-side CQRS commands."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryUpdate


@dataclass(frozen=True, slots=True)
class CreateCategoryCommand:
    """Create a category owned by the authenticated user."""

    user: User
    payload: CategoryCreate


@dataclass(frozen=True, slots=True)
class UpdateCategoryCommand:
    """Update a category owned by the authenticated user."""

    user: User
    category_id: UUID
    payload: CategoryUpdate


@dataclass(frozen=True, slots=True)
class DeleteCategoryCommand:
    """Delete a category owned by the authenticated user."""

    user: User
    category_id: UUID
