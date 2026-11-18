"""Derive wardrobe learning observations from actual conversation history."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.recommendation.outfit_diversity import silhouette_family
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext

_REFINEMENT_KIND_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bmore colorful\b|\badd color\b|\bmore colour\b|\bbrighter\b|\bmore vibrant\b", re.I), "colorful"),
    (re.compile(r"\bmore bold\b|\bbolder\b|\bmake it bold\b", re.I), "bold"),
    (re.compile(r"\bmore elegant\b|\bdressier\b|\bmore formal\b|\bmore refined\b|\bmore polished\b", re.I), "elegant"),
    (re.compile(r"\bmore casual\b|\bmore relaxed\b|\bdress down\b|\bless formal\b", re.I), "casual"),
    (re.compile(r"\bless bold\b|\bmore subtle\b|\bmore understated\b|\btoned down\b", re.I), "subtle"),
)

_STRUCTURED_SILHOUETTES = frozenset({"structured", "tailored", "blazer_led"})


@dataclass(frozen=True)
class StyleMemoryInsights:
    """Evidence-backed observations safe to surface in editorial guidance."""

    editorial_observations: tuple[str, ...] = ()


def analyze_conversation_style_memory(
    history: list[ConversationHistoryEntry],
    *,
    items_by_id: dict[object, WardrobeItemContext] | None = None,
) -> StyleMemoryInsights:
    """Return stylist observations only when history provides repeated evidence."""
    observations: list[str] = []

    refinement_counts = _count_refinement_kinds(history)
    if refinement_counts.get("colorful", 0) >= 2:
        observations.append(
            "You tend to refine outfits toward stronger color contrast."
        )
    if refinement_counts.get("bold", 0) >= 2:
        observations.append(
            "You often push looks toward bolder, more statement-driven styling."
        )
    if refinement_counts.get("elegant", 0) >= 2:
        observations.append(
            "You usually prefer elegant over casual combinations."
        )
    if refinement_counts.get("casual", 0) >= 2:
        observations.append(
            "You often steer outfits toward a more relaxed, casual mood."
        )

    structured_count = _count_structured_silhouettes(history, items_by_id)
    if structured_count >= 2:
        observations.append("You often choose structured silhouettes.")

    return StyleMemoryInsights(editorial_observations=tuple(observations))


def _count_refinement_kinds(history: list[ConversationHistoryEntry]) -> dict[str, int]:
    counts: dict[str, int] = {}
    saw_outfit = False
    for entry in history:
        if entry.outfit_generated:
            saw_outfit = True
            continue
        if entry.role != "user" or not saw_outfit:
            continue
        normalized = entry.content.strip()
        if not normalized:
            continue
        for pattern, kind in _REFINEMENT_KIND_PATTERNS:
            if pattern.search(normalized):
                counts[kind] = counts.get(kind, 0) + 1
                break
    return counts


def _count_structured_silhouettes(
    history: list[ConversationHistoryEntry],
    items_by_id: dict[object, WardrobeItemContext] | None,
) -> int:
    if not items_by_id:
        return 0
    count = 0
    for entry in history:
        if not entry.outfit_generated or not entry.generated_outfit_item_ids:
            continue
        pieces = tuple(
            items_by_id[item_id]
            for item_id in entry.generated_outfit_item_ids
            if item_id in items_by_id
        )
        if not pieces:
            continue
        if _is_structured_outfit(pieces):
            count += 1
    return count


def _is_structured_outfit(pieces: tuple[WardrobeItemContext, ...]) -> bool:
    family = silhouette_family(pieces)
    if family in _STRUCTURED_SILHOUETTES or "layered" in family:
        return True
    for item in pieces:
        descriptor = f"{item.category} {item.name}".lower()
        if any(token in descriptor for token in ("blazer", "structured", "tailored", "suit")):
            return True
    return False
