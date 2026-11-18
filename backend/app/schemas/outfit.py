"""Outfit request and response schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.clothing_item import ClothingItemResponse


class OutfitSort(str, Enum):
    """Supported sort orders for outfit listings."""

    NEWEST = "newest"
    OLDEST = "oldest"
    ALPHABETICAL = "alphabetical"


class OutfitCreate(BaseModel):
    """Payload for creating an outfit."""

    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    season: str | None = Field(default=None, max_length=50)
    occasion: str | None = Field(default=None, max_length=100)
    is_favorite: bool = False
    image_path: str | None = Field(default=None, max_length=512)
    generated_by: str | None = Field(default=None, max_length=32)
    source_conversation_id: UUID | None = None
    style_label: str | None = Field(default=None, max_length=100)
    color_strategy: str | None = Field(default=None, max_length=100)


class OutfitUpdate(BaseModel):
    """Payload for updating an outfit."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    season: str | None = Field(default=None, max_length=50)
    occasion: str | None = Field(default=None, max_length=100)
    is_favorite: bool | None = None
    image_path: str | None = Field(default=None, max_length=512)


class OutfitItemCreate(BaseModel):
    """Payload for adding a clothing item to an outfit."""

    clothing_item_id: UUID


class OutfitResponse(BaseModel):
    """Public outfit representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None = None
    season: str | None = None
    occasion: str | None = None
    is_favorite: bool
    image_path: str | None = None
    generated_by: str | None = None
    source_conversation_id: UUID | None = None
    style_label: str | None = None
    color_strategy: str | None = None
    created_at: datetime
    updated_at: datetime
    clothing_items: list[ClothingItemResponse] = Field(default_factory=list)


class OutfitListResponse(BaseModel):
    """List wrapper for outfits."""

    items: list[OutfitResponse]
    total: int
