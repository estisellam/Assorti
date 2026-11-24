"""Clothing write-side CQRS commands."""

from dataclasses import dataclass
from uuid import UUID

from app.models.user import User
from app.schemas.clothing_item import (
    ClothingItemCreate,
    ClothingItemUpdate,
    GarmentFashionMetadataUpdate,
    ImageCrop,
)


@dataclass(frozen=True, slots=True)
class CreateClothingCommand:
    """Create a clothing item for the authenticated user."""

    user: User
    payload: ClothingItemCreate


@dataclass(frozen=True, slots=True)
class UpdateClothingCommand:
    """Update a clothing item owned by the authenticated user."""

    user: User
    item_id: UUID
    payload: ClothingItemUpdate


@dataclass(frozen=True, slots=True)
class DeleteClothingCommand:
    """Delete a clothing item owned by the authenticated user."""

    user: User
    item_id: UUID


@dataclass(frozen=True, slots=True)
class ToggleFavoriteCommand:
    """Set the favorite flag on a clothing item."""

    user: User
    item_id: UUID
    is_favorite: bool = True


# Backward-compatible alias used by older tests/docs.
FavoriteClothingCommand = ToggleFavoriteCommand


@dataclass(frozen=True, slots=True)
class UploadClothingImageCommand:
    """Upload or replace a clothing item image."""

    user: User
    item_id: UUID
    filename: str | None
    content_type: str | None
    content: bytes


@dataclass(frozen=True, slots=True)
class RemoveClothingImageCommand:
    """Remove the image for a clothing item; the item itself is kept."""

    user: User
    item_id: UUID


@dataclass(frozen=True, slots=True)
class UpdateClothingImageCropCommand:
    """Set or clear the non-destructive crop rectangle for an item's image."""

    user: User
    item_id: UUID
    crop: ImageCrop | None


@dataclass(frozen=True, slots=True)
class UpdateClothingFashionMetadataCommand:
    """Persist reviewed fashion metadata for a clothing item."""

    user: User
    item_id: UUID
    payload: GarmentFashionMetadataUpdate


@dataclass(frozen=True, slots=True)
class ReanalyzeClothingCommand:
    """Re-run garment analysis for a clothing item."""

    user: User
    item_id: UUID
