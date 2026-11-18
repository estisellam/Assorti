"""Score wardrobe items for outfit assembly using structured metadata."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.ai.intelligence.color_strategy import evaluate_palette_alignment
from app.ai.intelligence.color_utils import (
    collect_garment_colors,
    color_family,
    garment_matches_requested_color,
    is_cool,
    is_colorful_garment,
    is_high_saturation,
    is_neutral,
    is_pastel,
    is_warm,
    normalize_colors,
)
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.recommendation.outfit_validator import colors_compatible
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.style_knowledge.style_registry import get_style_profile

_OCCASION_FORMALITY: dict[str, int] = {
    "work": 7,
    "office": 7,
    "business": 7,
    "wedding": 9,
    "formal": 9,
    "formal event": 9,
    "dinner": 6,
    "date night": 6,
    "cocktail": 7,
    "evening": 7,
    "party": 5,
    "vacation": 4,
    "casual": 3,
    "everyday": 3,
    "school": 3,
    "campus": 3,
}

@dataclass(frozen=True)
class OutfitScoringContext:
    """Signals used to score items for a specific outfit request."""

    occasion: str | None = None
    season: str | None = None
    style: str | None = None
    formality: int | None = None
    creativity_level: int | None = None
    footwear_preference: str | None = None
    color_constraints: tuple[str, ...] = ()
    color_strategy: str | None = None
    color_emphasis: float = 0.35
    recent_garment_usage: dict[UUID, int] | None = None
    required_item_ids: tuple[UUID, ...] = ()
    excluded_colors: tuple[str, ...] = ()
    no_heels: bool = False
    surprise_mode: bool = False
    require_footwear: bool = False
    color_preference_delta: dict[str, float] | None = None
    attribute_preference_delta: dict[str, dict[str, float]] | None = None
    temperature_intent: str | None = None
    weather_intent: str | None = None


def score_item(item: WardrobeItemContext, context: OutfitScoringContext) -> float:
    """Score how well an item fits the current outfit request."""
    return round(sum(score_item_breakdown(item, context).values()), 3)


def score_item_breakdown(item: WardrobeItemContext, context: OutfitScoringContext) -> dict[str, float]:
    """Development diagnostics: existing scoring factors only."""
    metadata = resolve_garment_metadata(item)
    parts: dict[str, float] = {"base": 1.0}

    if item.is_favorite:
        parts["wardrobe_favorite"] = 1.5

    if context.occasion:
        if metadata.matches_occasion(context.occasion):
            parts["occasion"] = 3.0
        elif item.occasion and context.occasion in item.occasion.lower():
            parts["occasion"] = 1.5
        else:
            parts["occasion"] = -0.25

    if context.season:
        if metadata.matches_season(context.season):
            parts["season"] = 2.5
        elif item.season and context.season in item.season.lower():
            parts["season"] = 1.5
        else:
            parts["season"] = -0.25

    if context.style:
        from app.ai.recommendation.style_profile_fit import score_garment_style_fit

        fit = score_garment_style_fit(item, context.style)
        style_score = 0.0
        if fit.score >= 2.0:
            style_score += fit.score
        elif fit.score > 0:
            style_score += fit.score * 0.65
        else:
            style_score -= 1.25
            if fit.mismatched_cues:
                style_score -= 0.35
        style_confidence = metadata.style_confidence_for(context.style)
        if style_confidence is not None:
            style_score += style_confidence * 1.5
        elif not metadata.style_profiles and fit.score <= 0:
            style_score -= 0.5
        elif any(context.style in tag.replace(" ", "_") for tag in item.tags):
            style_score += 1.0
        parts["style"] = style_score

    target_formality = context.formality or _target_formality(context.occasion, context.style)
    if metadata.formality_score is not None and target_formality is not None:
        distance = abs(metadata.formality_score - target_formality)
        parts["formality"] = max(0.0, 2.0 - distance * 0.4)

    if context.footwear_preference:
        category = item.category.lower()
        if "shoe" in category or any(token in category for token in ("heel", "loafer", "boot", "sneaker")):
            if context.footwear_preference == "heels" and "heel" in category.lower() + item.name.lower():
                parts["footwear_preference"] = 2.0
            elif context.footwear_preference == "flats" and any(
                token in category.lower() + item.name.lower()
                for token in ("flat", "loafer", "slide", "sneaker")
            ):
                parts["footwear_preference"] = 2.0
            else:
                parts["footwear_preference"] = -0.25

    if context.color_constraints:
        item_colors = collect_garment_colors(
            metadata.primary_color or item.color,
            *list(metadata.secondary_colors or []),
        )
        if any(
            garment_matches_requested_color(garment_colors=item_colors, requested_color=constraint)
            for constraint in context.color_constraints
        ):
            parts["requested_color"] = 5.5
        elif item_colors and not all(
            color in {"black", "white", "ivory", "cream", "beige", "grey", "gray", "taupe", "charcoal", "navy", "camel"}
            for color in item_colors
        ):
            parts["requested_color"] = -2.5

    if context.creativity_level and metadata.statement_piece:
        if context.creativity_level >= 4:
            parts["boldness"] = 1.25
        elif context.creativity_level <= 2 and not _prefers_colorful(context):
            parts["boldness"] = -0.75

    if _prefers_colorful(context) and is_colorful_garment(metadata.primary_color or item.color):
        parts["color_boldness"] = 2.0

    if context.style:
        profile = get_style_profile(context.style)
        silhouette = 0.0
        if profile is not None and profile.id in {"quiet_luxury", "old_money", "classic", "business"}:
            category_text = f"{item.category} {item.name}".lower()
            if any(token in category_text for token in ("sneaker", "trainer", "running")):
                silhouette -= 1.75
            if any(token in category_text for token in ("loafer", "flat", "pump")):
                silhouette += 1.25
        if profile is not None and profile.id in {"streetwear", "sporty"}:
            category_text = f"{item.category} {item.name}".lower()
            if any(token in category_text for token in ("sneaker", "trainer", "hoodie")):
                silhouette += 1.25
            if any(token in category_text for token in ("loafer", "heel", "pump")):
                silhouette -= 0.5
        if silhouette:
            parts["silhouette"] = silhouette

    if context.required_item_ids and item.id in context.required_item_ids:
        parts["must_include"] = 6.0

    if context.excluded_colors:
        item_colors = collect_garment_colors(
            metadata.primary_color or item.color,
            *list(metadata.secondary_colors or []),
        )
        if any(color in context.excluded_colors for color in item_colors):
            parts["excluded_color"] = -4.0

    if context.no_heels:
        from app.ai.recommendation.footwear import is_heeled_footwear

        if is_heeled_footwear(item, metadata):
            parts["no_heels"] = -3.5

    weather_fit = _item_weather_fit(item, context)
    if weather_fit:
        parts["weather_fit"] = weather_fit

    personal = 0.0
    if context.color_preference_delta:
        primary = (metadata.primary_color or item.color or "").lower()
        personal += context.color_preference_delta.get(primary, 0.0)
        for extra in metadata.secondary_colors or []:
            share = _color_share(metadata, extra)
            personal += context.color_preference_delta.get(str(extra).lower(), 0.0) * 0.35 * max(0.15, share)
    if context.attribute_preference_delta:
        personal += _attribute_preference_adjustment(metadata, context.attribute_preference_delta)
    if personal:
        parts["personal_explicit_preference"] = round(max(-0.7, min(0.7, personal)), 3)

    diversity = 0.0
    if context.surprise_mode and context.recent_garment_usage:
        usage = context.recent_garment_usage.get(item.id, 0)
        if usage == 0:
            diversity += 0.45
        elif usage >= 2:
            diversity -= 0.35
    if context.recent_garment_usage:
        usage = context.recent_garment_usage.get(item.id, 0)
        if usage >= 3:
            diversity -= min(1.8, 0.45 + (usage - 2) * 0.35)
        elif usage == 2:
            diversity -= 0.55
        elif usage == 1:
            diversity -= 0.2
        elif usage == 0:
            diversity += 0.25
    if diversity:
        parts["repetition_diversity"] = diversity

    return parts


def score_outfit_combination(
    pieces: tuple[WardrobeItemContext, ...],
    context: OutfitScoringContext,
) -> float:
    """Score a full outfit combination, including soft palette and style signals."""
    return round(sum(score_outfit_breakdown(pieces, context).values()), 3)


def score_outfit_breakdown(
    pieces: tuple[WardrobeItemContext, ...],
    context: OutfitScoringContext,
) -> dict[str, float]:
    """Transparent soft-score decomposition for a structurally valid outfit."""
    if not pieces:
        return {}

    parts: dict[str, float] = {"item_fit": sum(score_item(item, context) for item in pieces) / len(pieces)}
    if context.style:
        from app.ai.recommendation.style_profile_fit import score_outfit_style_fit

        outfit_fit = score_outfit_style_fit(pieces, context.style)
        if outfit_fit.score >= 3.0:
            parts["style_outfit_fit"] = 1.5
        elif outfit_fit.score >= 1.5:
            parts["style_outfit_fit"] = 0.5
        else:
            parts["style_outfit_fit"] = -1.25
    color_entries = _outfit_color_entries(pieces)
    colors = normalize_colors([entry["color"] for entry in color_entries])
    palette_score = _complete_palette_adjustment(color_entries)
    if len(colors) >= 2 and not colors_compatible(colors):
        parts["color_compatibility"] = -0.5
    if palette_score:
        parts["complete_palette"] = palette_score

    if _prefers_colorful(context) and any(
        is_colorful_garment(resolve_garment_metadata(item).primary_color or item.color)
        for item in pieces
    ):
        parts["color_boldness"] = 1.5

    if context.color_strategy:
        alignment_bonus, _, _ = evaluate_palette_alignment(
            colors,
            target_strategy=context.color_strategy,
            emphasis=context.color_emphasis,
        )
        parts["color_strategy"] = alignment_bonus
        if context.color_emphasis >= 0.55:
            non_neutral = [color for color in colors if not is_neutral(color)]
            if not non_neutral:
                parts["color_emphasis"] = -2.0
            elif context.color_emphasis >= 0.75:
                parts["color_emphasis"] = 0.75

    if context.required_item_ids:
        present = sum(1 for item in pieces if item.id in context.required_item_ids)
        if present == len(context.required_item_ids):
            parts["must_include"] = 2.5
        else:
            parts["must_include"] = -5.0

    from app.ai.recommendation.garment_semantics import outfit_semantic_score

    parts.update(outfit_semantic_score(pieces))
    pattern_score = _pattern_compatibility_score(pieces, context)
    if pattern_score:
        parts["pattern_compatibility"] = pattern_score
    weather_score = _outfit_weather_score(pieces, context)
    if weather_score:
        parts["weather_fit"] = weather_score
    return {key: round(value, 3) for key, value in parts.items()}


def _target_formality(occasion: str | None, style: str | None = None) -> int | None:
    formality: int | None = None
    if occasion:
        normalized = occasion.lower().replace("_", " ")
        for key, value in _OCCASION_FORMALITY.items():
            if key in normalized:
                formality = value
                break
        if formality is None:
            formality = _OCCASION_FORMALITY.get(normalized.replace(" ", "_"))
    style_key = (style or "").lower().replace("_", " ")
    if any(token in style_key for token in ("elegant", "formal", "polished")):
        formality = max(formality or 0, 7)
    return formality


def _prefers_colorful(context: OutfitScoringContext) -> bool:
    style_key = (context.style or "").lower().replace(" ", "_")
    return style_key in {
        "colorful",
        "bold",
        "editorial",
        "very_bold",
        "statement",
    } or (context.creativity_level is not None and context.creativity_level >= 4)


def _color_share(metadata, color: str) -> float:
    distribution = getattr(metadata, "color_distribution", None) or {}
    if not isinstance(distribution, dict) or not distribution:
        if (metadata.primary_color or "").lower() == color.lower():
            return 1.0
        return 0.25
    total = sum(int(value) for value in distribution.values() if str(value).isdigit() or isinstance(value, int))
    if total <= 0:
        return 0.25
    raw = distribution.get(color) or distribution.get(color.lower()) or 0
    try:
        return float(raw) / float(total)
    except (TypeError, ValueError):
        return 0.25


def _attribute_preference_adjustment(
    metadata,
    deltas: dict[str, dict[str, float]],
) -> float:
    values = {
        "subcategory": metadata.subcategory or metadata.shoe_type or metadata.bag_type,
        "material": metadata.material,
        "texture": metadata.texture,
        "silhouette": metadata.silhouette or metadata.fit,
        "fit": metadata.fit or metadata.silhouette,
        "pattern": metadata.pattern,
        "style": metadata.top_style(),
    }
    total = 0.0
    for dimension, value in values.items():
        if not value:
            continue
        total += (deltas.get(dimension) or {}).get(str(value).lower(), 0.0)
    return max(-0.45, min(0.45, total))


def _item_weather_fit(item: WardrobeItemContext, context: OutfitScoringContext) -> float:
    if context.temperature_intent != "hot":
        return 0.0
    metadata = resolve_garment_metadata(item)
    text = " ".join(
        str(part or "").lower()
        for part in (
            item.name,
            item.category,
            item.season,
            metadata.subcategory,
            metadata.material,
            metadata.texture,
            metadata.layer_role,
            metadata.sleeve_length,
            metadata.length,
            " ".join(metadata.temperature_suitability or []),
            " ".join(metadata.suitable_seasons or []),
        )
    )
    if any(token in text for token in ("linen", "cotton", "mesh", "sleeveless", "short", "summer", "breathable", "lightweight")):
        return 0.45
    if any(token in text for token in ("wool", "chunky_knit", "fuzzy", "coat", "sweater", "hoodie", "turtleneck", "winter")):
        return -2.4
    if metadata.layer_role == "outer":
        return -1.4
    return 0.0


def _outfit_weather_score(pieces: tuple[WardrobeItemContext, ...], context: OutfitScoringContext) -> float:
    if context.temperature_intent != "hot":
        return 0.0
    total = sum(_item_weather_fit(piece, context) for piece in pieces)
    warm_layers = sum(1 for piece in pieces if _item_weather_fit(piece, context) <= -1.4)
    if warm_layers >= 2:
        total -= 1.5
    return round(max(-5.0, min(1.0, total)), 3)


def _pattern_compatibility_score(
    pieces: tuple[WardrobeItemContext, ...],
    context: OutfitScoringContext,
) -> float:
    patterned: list[tuple[str, str, bool]] = []
    for item in pieces:
        metadata = resolve_garment_metadata(item)
        pattern = (metadata.pattern or "").lower()
        if not pattern or pattern == "solid":
            continue
        scale = (metadata.pattern_scale or "").lower()
        statement = bool(metadata.statement_piece) or (metadata.boldness_score or 0) >= 7
        patterned.append((pattern, scale, statement))
    if len(patterned) <= 1:
        return 0.0
    subtle_count = sum(1 for _, scale, _ in patterned if scale == "subtle")
    strong_count = sum(1 for _, scale, statement in patterned if scale in {"bold", "medium"} or statement)
    distinct_patterns = {pattern for pattern, _, _ in patterned}
    creativity = context.creativity_level or 3
    score = -0.55 * (len(patterned) - 1)
    if subtle_count >= len(patterned) - 1:
        score += 0.45
    if len(distinct_patterns) >= 3:
        score -= 1.1
    if strong_count >= 2:
        score -= 1.35
    if creativity >= 4:
        score += 0.65
    elif creativity <= 3 and strong_count >= 2:
        score -= 1.0
    return round(max(-4.0, min(0.8, score)), 3)


def _outfit_color_entries(pieces: tuple[WardrobeItemContext, ...]) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []
    for item in pieces:
        metadata = resolve_garment_metadata(item)
        color = normalize_colors([metadata.primary_color or item.color])
        if not color:
            continue
        entries.append(
            {
                "color": color[0],
                "bucket": item.category.lower(),
                "detail": (metadata.color_detail or "").lower(),
                "saturation": (metadata.saturation or "").lower(),
                "brightness": (metadata.brightness or "").lower(),
            }
        )
    return entries


def _complete_palette_adjustment(entries: list[dict[str, str]]) -> float:
    """Score complete-palette cohesion. Unknown color detail remains neutral."""
    colors = [entry["color"] for entry in entries if entry.get("color")]
    if len(colors) < 2:
        return 0.0
    non_neutral = [color for color in colors if not is_neutral(color)]
    neutrals = [color for color in colors if is_neutral(color)]
    if not non_neutral:
        return 0.35
    if len(non_neutral) == 1:
        return 0.38 if neutrals else 0.0

    score = 0.0
    families = {color_family(color) for color in non_neutral}
    high = [color for color in non_neutral if _entry_is_high_saturation(color, entries)]
    pastel = [color for color in non_neutral if _entry_is_pastel(color, entries)]
    has_neutral_support = bool(neutrals)

    if len(families) == 1:
        score += 0.35
        if _tonal_values_are_separated(non_neutral, entries):
            score += 0.28
        if len(high) >= 2 and not _tonal_values_are_separated(non_neutral, entries):
            score -= 0.45
    elif has_neutral_support and len(non_neutral) <= 2:
        score += 0.18
    elif len(families) >= 3:
        score -= 0.65

    if len(high) >= 2 and len(families) >= 2:
        score -= 0.55
    if high and pastel:
        score -= 0.45
    if _mixed_warm_cool_without_neutral(non_neutral, neutrals):
        score -= 0.35
    if has_neutral_support and len(high) == 1:
        score += 0.22
    if len(set(non_neutral)) >= 3 and len(high) >= 2:
        score -= 0.35

    return round(max(-1.4, min(0.9, score)), 3)


def _entry_is_high_saturation(color: str, entries: list[dict[str, str]]) -> bool:
    explicit = [entry.get("saturation") for entry in entries if entry.get("color") == color]
    if any(value in {"high", "bright", "vivid", "saturated"} for value in explicit):
        return True
    if any(value in {"low", "muted", "soft", "dusty"} for value in explicit):
        return False
    return is_high_saturation(color)


def _entry_is_pastel(color: str, entries: list[dict[str, str]]) -> bool:
    explicit = [entry.get("brightness") or entry.get("saturation") for entry in entries if entry.get("color") == color]
    if any(value in {"pale", "light", "soft", "pastel"} for value in explicit):
        return True
    return is_pastel(color)


def _tonal_values_are_separated(colors: list[str], entries: list[dict[str, str]]) -> bool:
    values = {
        (entry.get("brightness") or entry.get("detail") or "").lower()
        for entry in entries
        if entry.get("color") in colors
    }
    values.discard("")
    if values & {"dark", "deep"} and values & {"light", "pale", "soft"}:
        return True
    if {"red", "burgundy"}.issubset(set(colors)) and not any(_entry_is_high_saturation(color, entries) for color in colors):
        return True
    return False


def _mixed_warm_cool_without_neutral(non_neutral: list[str], neutrals: list[str]) -> bool:
    if neutrals:
        return False
    return any(is_warm(color) for color in non_neutral) and any(is_cool(color) for color in non_neutral)
