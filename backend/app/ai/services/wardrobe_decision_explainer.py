"""Explain wardrobe-aware styling decisions using owned inventory context."""

from __future__ import annotations

from collections import Counter

from app.ai.intelligence.color_utils import is_neutral, normalize_colors
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.recommendation.outfit_validator import category_bucket
from app.ai.schemas.wardrobe_context import WardrobeItemContext

_ROLE_LABELS: dict[str, str] = {
    "outer": "blazer or jacket",
    "top": "top",
    "bottom": "trouser or skirt",
    "dress": "dress",
    "shoe": "shoe",
}


def explain_wardrobe_decisions(
    selected_items: list[WardrobeItemContext],
    wardrobe_items: list[WardrobeItemContext],
    *,
    excluded_colors: tuple[str, ...] = (),
) -> list[str]:
    """Return short notes explaining why certain items or colors were avoided."""
    notes: list[str] = []
    selected_ids = {item.id for item in selected_items}

    for color in excluded_colors:
        normalized = color.strip().lower()
        if not normalized:
            continue
        count = _count_color_role(wardrobe_items, normalized)
        if count >= 2:
            notes.append(
                f"I avoided more {normalized} because you already have several pieces in that tone."
            )
        else:
            notes.append(f"I kept {normalized} out of this look as you requested.")

    role_counts = Counter(category_bucket(item.category) for item in wardrobe_items)
    selected_roles = {category_bucket(item.category) for item in selected_items}

    for role, label in _ROLE_LABELS.items():
        if role not in selected_roles and role_counts.get(role, 0) >= 3:
            duplicate_count = _count_similar_role_items(
                wardrobe_items,
                role=role,
                exclude_ids=selected_ids,
            )
            if duplicate_count >= 2:
                notes.append(
                    f"I avoided another {label} because you already have several pieces serving that role."
                )

    if not notes:
        notes.extend(_explain_palette_choice(selected_items, wardrobe_items))

    return notes[:3]


def _count_color_role(items: list[WardrobeItemContext], color: str) -> int:
    count = 0
    for item in items:
        colors = normalize_colors([item.color or "", resolve_garment_metadata(item).primary_color or ""])
        if any(color in normalized for normalized in colors):
            count += 1
    return count


def _count_similar_role_items(
    items: list[WardrobeItemContext],
    *,
    role: str,
    exclude_ids: set[object],
) -> int:
    count = 0
    for item in items:
        if item.id in exclude_ids:
            continue
        if category_bucket(item.category) == role:
            count += 1
    return count


def _explain_palette_choice(
    selected_items: list[WardrobeItemContext],
    wardrobe_items: list[WardrobeItemContext],
) -> list[str]:
    selected_colors = normalize_colors(
        [
            item.color or resolve_garment_metadata(item).primary_color or ""
            for item in selected_items
        ]
    )
    non_neutral_selected = [color for color in selected_colors if not is_neutral(color)]
    if not non_neutral_selected:
        return []

    dominant = Counter(non_neutral_selected).most_common(1)[0][0]
    wardrobe_color_count = _count_color_role(wardrobe_items, dominant)
    if wardrobe_color_count >= 4:
        return [
            f"I leaned into {dominant} here because it already reads as a signature tone in your wardrobe."
        ]
    return []
