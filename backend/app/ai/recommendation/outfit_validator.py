"""Validate assembled outfit candidates."""

from __future__ import annotations

from collections import Counter
from typing import Any, Iterable
from uuid import UUID

from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.engine_buckets import EXCLUSIVE_BUCKETS, engine_bucket
from app.ai.recommendation.garment_semantics import (
    dress_layer_is_compatible,
    resolve_garment_semantics,
    structural_layer_violations,
)
from app.ai.schemas.wardrobe_context import WardrobeItemContext

_NEUTRALS = frozenset({"black", "white", "gray", "grey", "beige", "cream", "navy", "brown", "tan", "neutral"})

_DUPLICATE_REASON_BY_BUCKET: dict[str, str] = {
    "top": "duplicate_tops",
    "bottom": "duplicate_bottoms",
    "dress": "duplicate_dresses",
    "shoe": "duplicate_shoes",
    "outer": "duplicate_outerwear",
    "bag": "duplicate_bags",
    "belt": "duplicate_belts",
    "scarf": "duplicate_scarves",
    "hat": "duplicate_hats",
    "watch": "duplicate_watches",
    "sunglasses": "duplicate_sunglasses",
}


def category_bucket(
    category: str,
    name: str | None = None,
    metadata: object | None = None,
) -> str:
    """Map a garment category (and optional name) to an engine bucket."""
    return engine_bucket(category, name, metadata=metadata)


def exclusive_category_violations(
    pieces: tuple[WardrobeItemContext, ...],
) -> tuple[str, ...]:
    """Return rejection reasons when exclusive category rules are violated.

    Exclusive categories (tops, bottoms, dress, shoes, outerwear, bag, …) may
    appear at most once. Dress is mutually exclusive with top and/or bottom.
    Jewelry may layer (multiple pieces allowed).
    """
    if not pieces:
        return ("empty_outfit",)

    buckets = [
        engine_bucket(item.category, item.name, metadata=item.fashion_metadata)
        for item in pieces
    ]
    bucket_counts = Counter(buckets)
    reasons: list[str] = []

    for bucket, count in bucket_counts.items():
        if count <= 1:
            continue
        if bucket == "jewelry":
            continue
        if bucket == "top":
            # A canonical base + mid pair is a deliberate layer, not a duplicate.
            continue
        if bucket in EXCLUSIVE_BUCKETS:
            reasons.append(_DUPLICATE_REASON_BY_BUCKET.get(bucket, "duplicate_bucket"))
        elif bucket != "other":
            reasons.append("duplicate_bucket")
        else:
            # Two unclassified items are still unsafe to wear as a single outfit.
            reasons.append("duplicate_bucket")

    has_dress = bucket_counts.get("dress", 0) > 0
    has_top = bucket_counts.get("top", 0) > 0
    has_bottom = bucket_counts.get("bottom", 0) > 0
    semantics = [resolve_garment_semantics(item) for item in pieces]
    dress_semantics = [item for item in semantics if item.slot == "dress"]
    top_semantics = [item for item in semantics if item.slot == "top"]
    if dress_semantics and top_semantics:
        dress = dress_semantics[0]
        if any(not dress_layer_is_compatible(dress, top) for top in top_semantics):
            reasons.append("dress_with_top")
    if has_dress and has_bottom:
        reasons.append("dress_with_bottom")
    if has_dress and (("dress_with_top" in reasons) or has_bottom):
        reasons.append("conflicting_core_garments")

    reasons.extend(structural_layer_violations(pieces))

    # Preserve stable unique order.
    return tuple(dict.fromkeys(reasons))


def validate_exclusive_categories(
    pieces: tuple[WardrobeItemContext, ...],
) -> tuple[bool, tuple[str, ...]]:
    """Return whether exclusive clothing categories are satisfied."""
    reasons = exclusive_category_violations(pieces)
    return not reasons, reasons


def validate_outfit(
    pieces: tuple[WardrobeItemContext, ...],
    *,
    context: Any = None,
) -> tuple[bool, tuple[str, ...]]:
    """Return whether an outfit is structurally wearable.

    Occasion, season, style, and color preferences influence scoring only.
    """
    require_footwear = bool(getattr(context, "require_footwear", False))
    structural_ok, reasons = validate_outfit_structure(pieces, require_footwear=require_footwear)
    if not structural_ok:
        return structural_ok, reasons
    weather_reasons = _weather_compatibility_violations(pieces, context=context)
    if weather_reasons:
        return False, weather_reasons
    return True, ()


def validate_outfit_structure(
    pieces: tuple[WardrobeItemContext, ...],
    *,
    require_footwear: bool = False,
) -> tuple[bool, tuple[str, ...]]:
    """Return whether an outfit has the minimum garments to be worn."""
    if not pieces:
        return False, ("empty_outfit",)

    exclusive_ok, exclusive_reasons = validate_exclusive_categories(pieces)
    if not exclusive_ok:
        return False, exclusive_reasons

    buckets = [
        engine_bucket(item.category, item.name, metadata=item.fashion_metadata)
        for item in pieces
    ]
    bucket_set = set(buckets)
    has_dress = "dress" in bucket_set
    has_top = "top" in bucket_set
    has_bottom = "bottom" in bucket_set
    has_top_bottom = has_top and has_bottom
    has_shoes = "shoe" in bucket_set

    if has_top and not has_bottom and not has_dress:
        if require_footwear and not has_shoes:
            return False, ("missing_core_garments",)
    if has_bottom and not has_top and not has_dress:
        if require_footwear and not has_shoes:
            return False, ("missing_core_garments",)

    if not has_dress and not has_top_bottom:
        return False, ("missing_core_garments",)
    if require_footwear and not has_shoes:
        return False, ("missing_footwear",)

    return True, ()


def filter_exclusive_valid_candidates(
    candidates: Iterable[OutfitCandidate],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> list[OutfitCandidate]:
    """Keep candidates that satisfy exclusive-category rules, preserving rank order.

    Invalid outfits are rejected entirely — callers must never ask the LLM to
    repair them. The next highest-scoring valid candidate is what remains first.
    """
    valid: list[OutfitCandidate] = []
    for candidate in candidates:
        pieces = tuple(
            items_by_id[item_id]
            for item_id in candidate.item_ids
            if item_id in items_by_id
        )
        if len(pieces) != len(candidate.item_ids):
            continue
        ok, _ = validate_exclusive_categories(pieces)
        if ok:
            valid.append(candidate)
    return valid


def select_first_exclusive_valid_candidate(
    candidates: Iterable[OutfitCandidate],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> OutfitCandidate | None:
    """Return the highest-ranked candidate that passes exclusive-category rules."""
    valid = filter_exclusive_valid_candidates(candidates, items_by_id=items_by_id)
    return valid[0] if valid else None


def colors_compatible(colors: list[str]) -> bool:
    """Return whether a palette is harmonious enough for ranking."""
    normalized = [color.lower() for color in colors if color]
    if len(set(normalized)) <= 2:
        return True
    if all(color in _NEUTRALS for color in normalized):
        return True
    if any(color in _NEUTRALS for color in normalized):
        return True
    return len(normalized) <= 3


def _weather_compatibility_violations(
    pieces: tuple[WardrobeItemContext, ...],
    *,
    context: Any = None,
) -> tuple[str, ...]:
    if getattr(context, "temperature_intent", None) != "hot":
        return ()
    warm = [_is_clearly_warm_for_hot_weather(item) for item in pieces]
    warm_count = sum(1 for value in warm if value)
    if warm_count >= 2:
        return ("hot_weather_warm_layers",)
    if warm_count >= 1 and any(_is_outer_layer(item) for item in pieces if _is_clearly_warm_for_hot_weather(item)):
        return ("hot_weather_heavy_outerwear",)
    return ()


def _is_outer_layer(item: WardrobeItemContext) -> bool:
    metadata = item.fashion_metadata
    bucket = engine_bucket(item.category, item.name, metadata=metadata)
    return bucket == "outer" or (metadata is not None and metadata.layer_role == "outer")


def _is_clearly_warm_for_hot_weather(item: WardrobeItemContext) -> bool:
    metadata = item.fashion_metadata
    text = " ".join(
        str(part or "").lower()
        for part in (
            item.name,
            item.category,
            item.season,
            getattr(metadata, "subcategory", None),
            getattr(metadata, "material", None),
            getattr(metadata, "texture", None),
            getattr(metadata, "sleeve_length", None),
            getattr(metadata, "neckline", None),
            " ".join(getattr(metadata, "temperature_suitability", []) or []),
            " ".join(getattr(metadata, "suitable_seasons", []) or []),
        )
    )
    if any(token in text for token in ("lightweight", "breathable", "linen", "mesh", "summer")):
        return False
    return any(
        token in text
        for token in (
            "wool",
            "chunky_knit",
            "fuzzy",
            "heavy",
            "winter",
            "coat",
            "puffer",
            "sweater",
            "hoodie",
            "turtleneck",
        )
    )
