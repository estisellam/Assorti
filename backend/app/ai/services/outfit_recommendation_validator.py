"""Validate outfit recommendations before caption generation."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from app.ai.recommendation.engine import OutfitCandidate


class OutfitRecommendationFailureReason(str, Enum):
    """Why an outfit recommendation cannot proceed to caption generation."""

    MISSING_RECOMMENDATION = "missing_recommendation"
    EMPTY_OUTFIT = "empty_outfit"
    MISSING_LOCKED_ITEMS = "missing_locked_items"
    MISSING_LOCKED_OUTFIT_ITEMS = "missing_locked_outfit_items"
    INCOMPLETE_LOCKED_ITEMS = "incomplete_locked_items"
    MISSING_RENDERABLE_ITEMS = "missing_renderable_items"


@dataclass(frozen=True)
class OutfitRecommendationValidation:
    """Result of validating a recommendation before caption generation."""

    is_valid: bool
    reason: OutfitRecommendationFailureReason | None = None


def validate_outfit_recommendation(
    *,
    outfit_candidate: OutfitCandidate | None,
    locked_item_ids: tuple[UUID, ...],
    locked_outfit_items: tuple[dict[str, str], ...],
) -> OutfitRecommendationValidation:
    """Return whether a recommendation is safe to send to the caption generator."""
    if outfit_candidate is None:
        return OutfitRecommendationValidation(
            is_valid=False,
            reason=OutfitRecommendationFailureReason.MISSING_RECOMMENDATION,
        )

    if not outfit_candidate.item_ids:
        return OutfitRecommendationValidation(
            is_valid=False,
            reason=OutfitRecommendationFailureReason.EMPTY_OUTFIT,
        )

    if not locked_item_ids:
        return OutfitRecommendationValidation(
            is_valid=False,
            reason=OutfitRecommendationFailureReason.MISSING_LOCKED_ITEMS,
        )

    if not locked_outfit_items:
        return OutfitRecommendationValidation(
            is_valid=False,
            reason=OutfitRecommendationFailureReason.MISSING_LOCKED_OUTFIT_ITEMS,
        )

    if len(locked_outfit_items) != len(locked_item_ids):
        return OutfitRecommendationValidation(
            is_valid=False,
            reason=OutfitRecommendationFailureReason.INCOMPLETE_LOCKED_ITEMS,
        )

    for item in locked_outfit_items:
        item_id = (item.get("id") or "").strip()
        item_name = (item.get("name") or "").strip()
        if not item_id or not item_name:
            return OutfitRecommendationValidation(
                is_valid=False,
                reason=OutfitRecommendationFailureReason.MISSING_RENDERABLE_ITEMS,
            )

    return OutfitRecommendationValidation(is_valid=True)


def can_generate_outfit_caption(validation: OutfitRecommendationValidation) -> bool:
    """Return True when the caption generator may run."""
    return validation.is_valid
