"""Reusable thermal semantics for outfit refinements."""

from __future__ import annotations

import re
from uuid import UUID

from app.ai.recommendation.active_outfit_state import ActiveOutfitState, slot_for_category
from app.ai.schemas.wardrobe_context import WardrobeItemContext

_COOLER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:i'?m\s+hot|too\s+warm|less\s+warm|make\s+it\s+cooler|something\s+lighter|too\s+hot)\b", re.I),
    re.compile(r"חם\s+לי|חם\s+מדי|פחות\s+חם|משהו\s+פחות\s+חם|תעשי\s+את\s+זה\s+פחות\s+חם|יותר\s+קליל"),
)

_WARM_MATERIALS = frozenset({"wool", "knit", "cashmere", "fleece", "tweed", "boucle", "suede"})
_WARM_TEXTURES = frozenset({"knit", "ribbed", "chunky", "fuzzy", "quilted", "padded"})
_WARM_SUBCATEGORIES = frozenset({"sweater", "cardigan", "jacket", "blazer", "coat", "hoodie"})
_REMOVABLE_WARM_SLOTS = frozenset({"outerwear", "layering", "scarf", "hat", "accessory", "top"})


def is_cooler_refinement(message: str) -> bool:
    """Return True when the user asks to reduce warmth on the active outfit."""
    text = (message or "").strip()
    return bool(text and any(pattern.search(text) for pattern in _COOLER_PATTERNS))


def item_thermal_burden(item: WardrobeItemContext) -> float:
    """Estimate warmth from canonical metadata, with category/name only as fallback."""
    metadata = item.fashion_metadata
    bucket = (metadata.engine_bucket if metadata else None) or ""
    subcategory = (metadata.subcategory if metadata else None) or ""
    material = (metadata.material if metadata else None) or ""
    texture = (metadata.texture if metadata else None) or ""
    layer_role = (metadata.layer_role if metadata else None) or ""
    seasons = tuple((metadata.suitable_seasons if metadata else []) or [])
    temperatures = tuple((metadata.temperature_suitability if metadata else []) or [])

    tokens = " ".join(
        str(value).lower().replace("_", " ")
        for value in (
            bucket,
            subcategory,
            material,
            texture,
            layer_role,
            item.category,
            item.name,
            *seasons,
            *temperatures,
        )
        if value
    )
    score = 0.0
    if bucket == "outer":
        score += 3.0
    if slot_for_category(item.category, item.name, item.fashion_metadata) in {"outerwear", "layering", "scarf", "hat"}:
        score += 2.0
    if any(token in tokens for token in _WARM_SUBCATEGORIES):
        score += 1.5
    if any(token in tokens for token in _WARM_MATERIALS):
        score += 1.2
    if any(token in tokens for token in _WARM_TEXTURES):
        score += 0.9
    if "winter" in tokens or "cold" in tokens:
        score += 1.0
    if "summer" in tokens or "hot" in tokens or "lightweight" in tokens or "linen" in tokens:
        score -= 0.8
    return max(0.0, round(score, 3))


def outfit_thermal_burden(item_ids: tuple[UUID, ...], *, items_by_id: dict[UUID, WardrobeItemContext]) -> float:
    """Return aggregate outfit warmth for deterministic before/after checks."""
    return round(sum(item_thermal_burden(items_by_id[item_id]) for item_id in item_ids if item_id in items_by_id), 3)


def removable_warm_slots(
    active_outfit: ActiveOutfitState,
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> tuple[str, ...]:
    """Return active slots whose removal can reduce warmth without changing core pieces."""
    scored: list[tuple[float, str]] = []
    for slot, item_id in active_outfit.selected_items.items():
        item = items_by_id.get(item_id)
        if item is None:
            continue
        resolved_slot = slot_for_category(item.category, item.name, item.fashion_metadata)
        if slot not in _REMOVABLE_WARM_SLOTS and resolved_slot not in _REMOVABLE_WARM_SLOTS:
            continue
        warmth = item_thermal_burden(item)
        if warmth <= 0:
            continue
        scored.append((warmth, slot))
    scored.sort(reverse=True)
    return tuple(slot for _, slot in scored)
