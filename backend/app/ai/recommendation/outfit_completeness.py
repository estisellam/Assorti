"""Rules for complete outfit requirements and footwear expectations."""

from __future__ import annotations

import re
from uuid import UUID

_COMPLETE_OUTFIT_PATTERN = re.compile(
    r"""
    \b(?:complete|full|whole|entire)(?:\s+\w+){0,6}\s+(?:outfit|look|ensemble)\b
    |
    \b(?:build|create|put\s+together)(?:\s+\w+){0,8}\s+(?:a\s+)?(?:complete|full|whole)\s+(?:outfit|look)\b
    |
    \bcomplete\s+(?:the\s+)?look\b
    |
    \b(?:wearable|finished)\s+(?:outfit|look)\b
    """,
    re.I | re.X,
)


def is_complete_outfit_request(message: str) -> bool:
    """Return True when the user expects a wearable multi-piece outfit."""
    normalized = message.strip()
    if not normalized:
        return False
    return bool(_COMPLETE_OUTFIT_PATTERN.search(normalized))


def has_core_garment(selected_items: dict[str, UUID]) -> bool:
    """Return True when a dress/jumpsuit or top+bottom core is present."""
    slots = set(selected_items)
    if "dress" in slots or "jumpsuit" in slots:
        return True
    return "top" in slots and "bottom" in slots


def compute_missing_required_slots(
    selected_items: dict[str, UUID],
    *,
    goal: str = "complete_outfit",
) -> tuple[str, ...]:
    """Return required slots still missing from the active outfit."""
    if goal != "complete_outfit":
        return ()
    if not has_core_garment(selected_items):
        return ("top", "bottom", "shoes")
    if "shoes" not in selected_items:
        return ("shoes",)
    return ()


def requires_footwear(
    selected_items: dict[str, UUID],
    *,
    complete_requested: bool,
) -> bool:
    """Return True when footwear must be included in candidate validation."""
    if complete_requested:
        return True
    return "shoes" in compute_missing_required_slots(selected_items)


__all__ = [
    "compute_missing_required_slots",
    "has_core_garment",
    "is_complete_outfit_request",
    "requires_footwear",
]
