"""Build tasteful outfit names and stylist metadata from wardrobe pieces."""

from __future__ import annotations

from uuid import UUID

from app.ai.intelligence.color_utils import is_neutral, normalize_colors
from app.ai.persona.expressions import pick_phrase
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.recommendation.outfit_clustering import _palette_family, _style_family
from app.ai.recommendation.outfit_diversity import silhouette_family
from app.ai.schemas.wardrobe_context import WardrobeItemContext

_EVENING_NAMES: tuple[str, ...] = (
    "Paris Evening",
    "Midnight Edit",
    "Evening Lines",
)
_OFFICE_NAMES: tuple[str, ...] = (
    "Quiet Office",
    "Soft Tailoring",
    "Modern Minimal",
)
_WEEKEND_NAMES: tuple[str, ...] = (
    "Quiet Weekend",
    "Weekend Ease",
    "Off-Duty Chic",
)
_COLOR_NAMES: tuple[str, ...] = (
    "Summer Riviera",
    "Color Story",
    "Vivid Contrast",
)
_NEUTRAL_NAMES: tuple[str, ...] = (
    "Editorial Monochrome",
    "Modern Minimal",
    "Quiet Luxury",
)
_ELEGANT_NAMES: tuple[str, ...] = (
    "Soft Tailoring",
    "Refined Elegance",
    "Paris Evening",
)
_DEFAULT_NAMES: tuple[str, ...] = (
    "Curated Look",
    "Styled Edit",
    "Signature Look",
)

_STYLE_FAMILY_LABELS: dict[str, str] = {
    "classic": "Classic",
    "elegant": "Elegant",
    "minimal": "Minimal",
    "bold": "Bold",
    "editorial": "Editorial",
    "mixed": "Eclectic mix",
    "casual": "Casual",
}


def build_generated_outfit_metadata(
    *,
    item_ids: tuple[UUID, ...],
    items_by_id: dict[UUID, WardrobeItemContext],
    occasion: str | None,
    style: str | None,
    season: str | None,
    reasoning_summary: str | None,
    wardrobe_decision_notes: list[str],
    refinement_kind: str | None = None,
    locale: str | None = None,
) -> dict[str, str | None]:
    """Return name, palette, style family, and stylist notes for a generated outfit."""
    pieces = tuple(items_by_id[item_id] for item_id in item_ids if item_id in items_by_id)
    palette_key = _palette_family(pieces) if pieces else "neutral"
    style_key = _style_family(pieces) if pieces else "mixed"
    silhouette = silhouette_family(pieces) if pieces else "unknown"

    name = build_outfit_name(
        item_ids=item_ids,
        occasion=occasion,
        palette_key=palette_key,
        style_key=style_key,
        silhouette=silhouette,
        refinement_kind=refinement_kind,
    )
    dominant_palette = format_dominant_palette(pieces)
    style_family = format_style_family(style_key, style=style)
    stylist_notes = build_stylist_notes(
        reasoning_summary=reasoning_summary,
        wardrobe_decision_notes=wardrobe_decision_notes,
        occasion=occasion,
        dominant_palette=dominant_palette,
        style_family=style_family,
    )
    return {
        "name": name,
        "dominant_palette": dominant_palette,
        "style_family": style_family,
        "stylist_notes": stylist_notes,
    }


def build_outfit_name(
    *,
    item_ids: tuple[UUID, ...],
    occasion: str | None,
    palette_key: str,
    style_key: str,
    silhouette: str,
    refinement_kind: str | None = None,
) -> str:
    """Return a deterministic, tasteful outfit name based on the look."""
    candidates: list[str] = []
    occasion_text = (occasion or "").lower().replace("_", " ")

    if any(token in occasion_text for token in ("evening", "dinner", "cocktail", "formal", "wedding")):
        candidates.extend(_EVENING_NAMES)
    if any(token in occasion_text for token in ("office", "work", "meeting", "business")):
        candidates.extend(_OFFICE_NAMES)
    if any(token in occasion_text for token in ("weekend", "casual", "everyday", "brunch")):
        candidates.extend(_WEEKEND_NAMES)

    if palette_key.startswith("accent_") or refinement_kind == "colorful":
        candidates.extend(_COLOR_NAMES)
    if palette_key == "neutral" or "monochrome" in palette_key:
        candidates.extend(_NEUTRAL_NAMES)
    if style_key in {"elegant", "classic"} or refinement_kind == "elegant":
        candidates.extend(_ELEGANT_NAMES)
    if "structured" in silhouette or "tailored" in silhouette or "blazer" in silhouette:
        candidates.append("Soft Tailoring")

    if not candidates:
        candidates.extend(_DEFAULT_NAMES)

    unique_candidates = tuple(dict.fromkeys(candidates))
    seed = ":".join(str(item_id) for item_id in sorted(item_ids, key=str))
    return pick_phrase(unique_candidates, seed=f"outfit-name:{seed}")


def format_dominant_palette(pieces: tuple[WardrobeItemContext, ...]) -> str:
    """Return a human-readable palette label for the outfit."""
    colors = normalize_colors(
        [
            resolve_garment_metadata(item).primary_color or item.color or ""
            for item in pieces
        ]
    )
    if not colors:
        return "Neutral palette"
    non_neutral = [color for color in colors if not is_neutral(color)]
    if not non_neutral:
        return "Neutral palette"
    if len(non_neutral) == 1:
        return f"{non_neutral[0].title()} accent"
    return " + ".join(color.title() for color in non_neutral[:3])


def format_style_family(style_key: str, *, style: str | None = None) -> str:
    """Return a readable style-family label."""
    if style_key in _STYLE_FAMILY_LABELS:
        return _STYLE_FAMILY_LABELS[style_key]
    if style:
        cleaned = style.replace("_", " ").strip()
        if cleaned:
            return cleaned.title()
    return style_key.replace("_", " ").title()


def build_stylist_notes(
    *,
    reasoning_summary: str | None,
    wardrobe_decision_notes: list[str],
    occasion: str | None,
    dominant_palette: str,
    style_family: str,
) -> str:
    """Compose stylist notes suitable for saving with the outfit."""
    parts: list[str] = []
    if reasoning_summary and reasoning_summary.strip():
        parts.append(reasoning_summary.strip().rstrip("."))
    parts.extend(note.strip().rstrip(".") for note in wardrobe_decision_notes if note.strip())

    context_bits: list[str] = []
    if style_family:
        context_bits.append(style_family.lower())
    if dominant_palette:
        context_bits.append(dominant_palette.lower())
    if occasion:
        context_bits.append(f"for {occasion.replace('_', ' ')}")

    if context_bits and not parts:
        parts.append(f"A {' · '.join(context_bits)} look curated from your wardrobe")
    elif context_bits:
        parts.append(f"Palette: {dominant_palette}. Style family: {style_family}.")

    if not parts:
        return "Curated by Adèle from your styling session."
    return ". ".join(part if part.endswith(".") else f"{part}." for part in parts)
