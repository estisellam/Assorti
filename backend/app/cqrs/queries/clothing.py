"""Clothing read-side CQRS queries."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User
from app.repositories.clothing_item_repository import ClothingItemFilters
from app.schemas.clothing_item import ClothingItemSort


@dataclass(frozen=True, slots=True)
class GetWardrobeQuery:
    """Return the authenticated user's full wardrobe listing."""

    user: User
    filters: ClothingItemFilters
    sort: ClothingItemSort


@dataclass(frozen=True, slots=True)
class GetClothingQuery:
    """Return a single clothing item by identifier."""

    user: User
    item_id: UUID


# University / documentation alias.
GetClothingItemQuery = GetClothingQuery


@dataclass(frozen=True, slots=True)
class SearchClothingQuery:
    """Search clothing items with optional filters."""

    user: User
    filters: ClothingItemFilters
    sort: ClothingItemSort
