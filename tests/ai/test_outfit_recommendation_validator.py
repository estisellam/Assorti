"""Tests for outfit recommendation validation before caption generation."""

from uuid import UUID

from app.ai.recommendation.engine import OutfitCandidate
from app.ai.services.outfit_recommendation_validator import (
    OutfitRecommendationFailureReason,
    can_generate_outfit_caption,
    validate_outfit_recommendation,
)


def _candidate(*item_ids: UUID) -> OutfitCandidate:
    return OutfitCandidate(item_ids=item_ids, score=0.82, rationale_tags=("classic_combination",))


def test_missing_recommendation_is_invalid() -> None:
    result = validate_outfit_recommendation(
        outfit_candidate=None,
        locked_item_ids=(),
        locked_outfit_items=(),
    )
    assert result.is_valid is False
    assert result.reason == OutfitRecommendationFailureReason.MISSING_RECOMMENDATION
    assert can_generate_outfit_caption(result) is False


def test_empty_outfit_is_invalid() -> None:
    result = validate_outfit_recommendation(
        outfit_candidate=_candidate(),
        locked_item_ids=(),
        locked_outfit_items=(),
    )
    assert result.is_valid is False
    assert result.reason == OutfitRecommendationFailureReason.EMPTY_OUTFIT


def test_missing_locked_outfit_items_is_invalid() -> None:
    item_id = UUID("11111111-1111-4111-8111-111111111101")
    result = validate_outfit_recommendation(
        outfit_candidate=_candidate(item_id),
        locked_item_ids=(item_id,),
        locked_outfit_items=(),
    )
    assert result.is_valid is False
    assert result.reason == OutfitRecommendationFailureReason.MISSING_LOCKED_OUTFIT_ITEMS


def test_incomplete_locked_items_is_invalid() -> None:
    top_id = UUID("11111111-1111-4111-8111-111111111101")
    bottom_id = UUID("22222222-2222-4222-8222-222222222222")
    result = validate_outfit_recommendation(
        outfit_candidate=_candidate(top_id, bottom_id),
        locked_item_ids=(top_id, bottom_id),
        locked_outfit_items=({"id": str(top_id), "name": "Silk Blouse", "category": "Top"},),
    )
    assert result.is_valid is False
    assert result.reason == OutfitRecommendationFailureReason.INCOMPLETE_LOCKED_ITEMS


def test_missing_renderable_item_fields_is_invalid() -> None:
    item_id = UUID("11111111-1111-4111-8111-111111111101")
    result = validate_outfit_recommendation(
        outfit_candidate=_candidate(item_id),
        locked_item_ids=(item_id,),
        locked_outfit_items=({"id": str(item_id), "name": "", "category": "Top"},),
    )
    assert result.is_valid is False
    assert result.reason == OutfitRecommendationFailureReason.MISSING_RENDERABLE_ITEMS


def test_valid_recommendation_passes() -> None:
    top_id = UUID("11111111-1111-4111-8111-111111111101")
    bottom_id = UUID("22222222-2222-4222-8222-222222222222")
    shoe_id = UUID("33333333-3333-4333-8333-333333333333")
    locked_items = (
        {"id": str(top_id), "name": "Silk Blouse", "category": "Top"},
        {"id": str(bottom_id), "name": "Cream Skirt", "category": "Skirt"},
        {"id": str(shoe_id), "name": "Black Heels", "category": "Shoes"},
    )
    result = validate_outfit_recommendation(
        outfit_candidate=_candidate(top_id, bottom_id, shoe_id),
        locked_item_ids=(top_id, bottom_id, shoe_id),
        locked_outfit_items=locked_items,
    )
    assert result.is_valid is True
    assert can_generate_outfit_caption(result) is True
