"""Complete wardrobe indexing for the outfit engine."""

from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex

__all__ = [
    "CachedOutfitWardrobeProvider",
    "IndexedGarment",
    "OutfitWardrobeProvider",
    "WardrobeIndex",
]


def __getattr__(name: str):
    if name in {"CachedOutfitWardrobeProvider", "OutfitWardrobeProvider"}:
        from app.ai.wardrobe_index.provider import (
            CachedOutfitWardrobeProvider,
            OutfitWardrobeProvider,
        )

        return {
            "CachedOutfitWardrobeProvider": CachedOutfitWardrobeProvider,
            "OutfitWardrobeProvider": OutfitWardrobeProvider,
        }[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
