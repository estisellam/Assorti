"""Clothing item request and response schemas."""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.ai.schemas.garment_metadata import GarmentFashionMetadata


class ImageCrop(BaseModel):
    """Non-destructive crop rectangle applied on top of the original image.

    x/y/width/height are fractions (0-1) of the original image's dimensions,
    so they stay valid regardless of what size the image is displayed at.
    rotation is a clockwise quarter-turn count applied before cropping.
    """

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)
    rotation: int = Field(default=0)

    @model_validator(mode="after")
    def _validate(self) -> "ImageCrop":
        if self.rotation not in (0, 90, 180, 270):
            raise ValueError("rotation must be one of 0, 90, 180, 270")
        if self.x + self.width > 1 + 1e-6:
            raise ValueError("crop rectangle extends past the right edge of the image")
        if self.y + self.height > 1 + 1e-6:
            raise ValueError("crop rectangle extends past the bottom edge of the image")
        return self


class ClothingItemSort(str, Enum):
    """Supported sort orders for clothing item listings."""

    NEWEST = "newest"
    OLDEST = "oldest"
    ALPHABETICAL = "alphabetical"


class ClothingItemCreate(BaseModel):
    """Payload for creating a clothing item."""

    name: str = Field(min_length=1, max_length=255)
    category_id: UUID
    color: str | None = Field(default=None, max_length=100)
    brand: str | None = Field(default=None, max_length=255)
    size: str | None = Field(default=None, max_length=50)
    season: str | None = Field(default=None, max_length=50)
    occasion: str | None = Field(default=None, max_length=100)
    image_path: str | None = Field(default=None, max_length=512)
    notes: str | None = None
    is_favorite: bool = False


class ClothingItemUpdate(BaseModel):
    """Payload for updating a clothing item."""

    @model_validator(mode="before")
    @classmethod
    def reject_null_required_fields(cls, data):
        if isinstance(data, dict):
            for field in ("name", "category_id", "is_favorite", "analysis_status"):
                if field in data and data[field] is None:
                    raise ValueError(f"{field} cannot be null")
        return data

    name: str | None = Field(default=None, min_length=1, max_length=255)
    category_id: UUID | None = None
    color: str | None = Field(default=None, max_length=100)
    brand: str | None = Field(default=None, max_length=255)
    size: str | None = Field(default=None, max_length=50)
    season: str | None = Field(default=None, max_length=50)
    occasion: str | None = Field(default=None, max_length=100)
    image_path: str | None = Field(default=None, max_length=512)
    image_crop: ImageCrop | None = None
    notes: str | None = None
    is_favorite: bool | None = None
    fashion_metadata: GarmentFashionMetadata | None = None
    analysis_status: str | None = None


class GarmentFashionMetadataUpdate(BaseModel):
    """Payload for saving user-reviewed fashion metadata."""

    fashion_metadata: GarmentFashionMetadata


class ClothingItemResponse(BaseModel):
    """Public clothing item representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    category_id: UUID
    category_name: str
    color: str | None = None
    brand: str | None = None
    size: str | None = None
    season: str | None = None
    occasion: str | None = None
    image_path: str | None = None
    image_crop: ImageCrop | None = None
    notes: str | None = None
    is_favorite: bool
    fashion_metadata: GarmentFashionMetadata | None = None
    analysis_status: str = "pending"
    analysis_ran: bool = False
    analysis_failed: bool = False
    review_needed: bool = True
    created_at: datetime
    updated_at: datetime


class ClothingItemListResponse(BaseModel):
    """Paginated-like list wrapper for clothing items."""

    items: list[ClothingItemResponse]
    total: int
