"""Detect Match This Item / wardrobe compatibility requests."""

from __future__ import annotations

from app.ai.schemas.item_evaluation import ItemEvaluationMetadata


_ITEM_EVALUATION_START_PHRASES: tuple[str, ...] = (
    "evaluate how a new",
    "evaluate this item",
    "rate this item",
    "analyze this item",
    "fit my wardrobe",
    "new clothing item",
    "uploaded item",
    "does this item",
    "worth adding",
    "match this item",
)


def is_item_evaluation_request(message: str) -> bool:
    """Return True when the user is starting or continuing item evaluation."""
    normalized = message.strip().lower()
    return any(phrase in normalized for phrase in _ITEM_EVALUATION_START_PHRASES)


def has_item_evaluation_input(
    metadata: ItemEvaluationMetadata | None,
) -> bool:
    """Return True when structured item metadata is available for analysis."""
    return metadata is not None
