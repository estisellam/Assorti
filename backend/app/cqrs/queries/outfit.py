"""Outfit read-side CQRS queries."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User
from app.repositories.outfit_repository import OutfitFilters
from app.schemas.outfit import OutfitSort


@dataclass(frozen=True, slots=True)
class GetOutfitsQuery:
    """Return outfits for the authenticated user."""

    user: User
    filters: OutfitFilters
    sort: OutfitSort


@dataclass(frozen=True, slots=True)
class GetOutfitQuery:
    """Return a single outfit by identifier."""

    user: User
    outfit_id: UUID


@dataclass(frozen=True, slots=True)
class GetOutfitItemsQuery:
    """Return an outfit with all linked clothing items."""

    user: User
    outfit_id: UUID
