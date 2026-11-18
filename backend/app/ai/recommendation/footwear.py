"""Helpers for heel / footwear hard constraints."""

from __future__ import annotations

from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext

_HEELED_TOKENS = ("heel", "pump", "stiletto", "kitten heel")
_FLAT_TOKENS = ("flat", "sneaker", "loafer", "sandal", "bootie")
_HEELED_CATEGORIES = frozenset({"heel", "high", "stiletto", "pump", "kitten", "block"})


def is_heeled_footwear(
    item: WardrobeItemContext,
    metadata: GarmentFashionMetadata | None = None,
) -> bool:
    """True when the item is a heeled shoe using metadata first, then name heuristics."""
    meta = metadata or item.fashion_metadata
    if meta is not None:
        heel_category = (meta.heel_category or "").strip().lower()
        if heel_category in _HEELED_CATEGORIES:
            return True
        heel_height = (meta.heel_height or "").strip().lower()
        if heel_height and heel_height not in {"flat", "none", "0", "zero", "n/a"}:
            if any(token in heel_height for token in ("heel", "high", "mid", "stiletto", "cm", "inch")):
                return True
            if heel_height.isdigit() and int(heel_height) > 0:
                return True
        shoe_type = (meta.shoe_type or "").strip().lower()
        if shoe_type in {"heel", "pump", "stiletto"}:
            return True
    lowered = f"{item.category} {item.name}".lower()
    if any(token in lowered for token in _HEELED_TOKENS):
        if any(token in lowered for token in ("no heel", "without heel", "flat heel")):
            return False
        return True
    return False
