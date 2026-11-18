"""Category read-side CQRS queries."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User


@dataclass(frozen=True, slots=True)
class GetCategoriesQuery:
    """Return categories visible to the authenticated user."""

    user: User


@dataclass(frozen=True, slots=True)
class GetCategoryQuery:
    """Return a single category by identifier."""

    user: User
    category_id: UUID
