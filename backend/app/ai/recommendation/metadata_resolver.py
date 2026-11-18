"""Resolve garment metadata from stored or legacy item fields."""

from __future__ import annotations

from app.ai.intelligence.inference import infer_silhouette, infer_textures, is_statement_candidate
from app.ai.schemas.garment_metadata import GarmentFashionMetadata, ScoredValue
from app.ai.schemas.wardrobe_context import WardrobeItemContext

_OCCASION_MAP: dict[str, str] = {
    "work": "office",
    "office": "office",
    "business": "office",
    "casual": "everyday",
    "everyday": "everyday",
    "weekend": "everyday",
    "school": "everyday",
    "campus": "everyday",
    "university": "everyday",
    "college": "everyday",
    "dinner": "dinner",
    "date": "date night",
    "wedding": "wedding",
    "party": "party",
    "vacation": "vacation",
    "travel": "travel",
    "formal": "formal event",
    "evening": "cocktail",
}

_STYLE_FROM_TAGS: dict[str, str] = {
    "quiet_luxury": "quiet luxury",
    "old_money": "old money",
    "minimal": "minimalist",
    "minimalist": "minimalist",
    "parisian_chic": "parisian chic",
    "streetwear": "streetwear",
    "business": "business professional",
    "smart_casual": "smart casual",
    "romantic": "romantic",
    "boho": "boho",
    "editorial": "editorial",
    "bold": "bold",
    "classic": "classic",
}


def resolve_garment_metadata(item: WardrobeItemContext) -> GarmentFashionMetadata:
    """Resolve garment facts. Order:

    1. stored fashion_metadata (including user-confirmed V2 fields)
    2. ClothingItem columns via derived profile (color, season, occasion, tags)
    3. category/name heuristics inside derived profile
    """
    if item.fashion_metadata is not None:
        stored = item.fashion_metadata
        if not stored.primary_color and item.color:
            return stored.model_copy(update={"primary_color": item.color.lower()})
        return stored
    return _derive_metadata(item)


def _derive_metadata(item: WardrobeItemContext) -> GarmentFashionMetadata:
    tags = [str(tag) for tag in item.tags]
    textures = infer_textures(name=item.name, category=item.category, tags=tags)
    silhouette = infer_silhouette(name=item.name, category=item.category, tags=tags)
    style_profiles: list[ScoredValue] = []
    for tag in tags:
        normalized = tag.lower().replace(" ", "_")
        if normalized in _STYLE_FROM_TAGS:
            style_profiles.append(
                ScoredValue(value=_STYLE_FROM_TAGS[normalized], confidence=0.6)
            )
    seasons: list[str] = []
    if item.season:
        seasons.append(item.season.lower())
    occasions: list[str] = []
    if item.occasion:
        mapped = _OCCASION_MAP.get(item.occasion.lower(), item.occasion.lower())
        occasions.append(mapped)
    return GarmentFashionMetadata(
        category=item.category,
        primary_color=(item.color or "").lower() or None,
        material=textures[0] if textures else None,
        texture=textures[0] if textures else None,
        fit=silhouette,
        style_profiles=style_profiles,
        suitable_seasons=seasons,
        occasions=occasions,
        statement_piece=is_statement_candidate(
            name=item.name,
            category=item.category,
            color=item.color,
            tags=tags,
        ),
        formality_score=_infer_formality(item.category, occasions),
        versatility="moderately versatile",
    )


def _infer_formality(category: str, occasions: list[str]) -> int:
    lowered = category.lower()
    if any(token in lowered for token in ("gown", "dress", "blazer", "suit")):
        base = 7
    elif any(token in lowered for token in ("sneaker", "hoodie", "tee", "t-shirt")):
        base = 3
    else:
        base = 5
    if any(token in occasions for token in ("formal event", "wedding", "cocktail")):
        return min(10, base + 2)
    if "everyday" in occasions:
        return max(1, base - 1)
    return base
