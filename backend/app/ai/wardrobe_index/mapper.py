"""Map persisted clothing items into engine-ready wardrobe context items."""

from __future__ import annotations

from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.garment_display import localize_garment_display_name
from app.models.clothing_item import ClothingItem


def map_clothing_items(items: list[ClothingItem], *, locale: str | None = None) -> list[WardrobeItemContext]:
    """Convert owned clothing rows into sanitized wardrobe item context."""
    mapped: list[WardrobeItemContext] = []
    for item in items:
        fashion_metadata = None
        if isinstance(item.fashion_metadata, dict):
            fashion_metadata = GarmentFashionMetadata.model_validate(item.fashion_metadata)
        display_name = localize_garment_display_name(
            item=item,
            metadata=fashion_metadata,
            locale=locale,
        )
        mapped.append(
            WardrobeItemContext(
                id=item.id,
                name=display_name,
                category=item.category.name,
                color=item.color,
                season=item.season,
                occasion=item.occasion,
                brand=item.brand,
                is_favorite=item.is_favorite,
                tags=[str(tag) for tag in (item.tags or [])],
                fashion_metadata=fashion_metadata,
                image_path=item.image_path,
                image_crop=item.image_crop if isinstance(item.image_crop, dict) else None,
            )
        )
    return mapped
