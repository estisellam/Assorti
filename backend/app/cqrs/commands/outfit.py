"""Outfit write-side CQRS commands."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User
from app.schemas.outfit import OutfitCreate, OutfitUpdate


@dataclass(frozen=True, slots=True)
class CreateOutfitCommand:
    """Persist a new outfit for the authenticated user."""

    user: User
    payload: OutfitCreate


# Backward-compatible alias.
SaveOutfitCommand = CreateOutfitCommand


@dataclass(frozen=True, slots=True)
class UpdateOutfitCommand:
    """Update an outfit owned by the authenticated user."""

    user: User
    outfit_id: UUID
    payload: OutfitUpdate


@dataclass(frozen=True, slots=True)
class DeleteOutfitCommand:
    """Delete an outfit owned by the authenticated user."""

    user: User
    outfit_id: UUID


@dataclass(frozen=True, slots=True)
class ToggleFavoriteOutfitCommand:
    """Set the favorite flag on an outfit."""

    user: User
    outfit_id: UUID
    is_favorite: bool = True


@dataclass(frozen=True, slots=True)
class AddOutfitItemCommand:
    """Add a clothing item to an outfit."""

    user: User
    outfit_id: UUID
    clothing_item_id: UUID


@dataclass(frozen=True, slots=True)
class RemoveOutfitItemCommand:
    """Remove a clothing item from an outfit."""

    user: User
    outfit_id: UUID
    clothing_item_id: UUID
