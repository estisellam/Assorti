"""Tests for strict caption grounding against locked outfits."""

import json
from uuid import UUID

import pytest

from app.ai.schemas.intent import AdelleIntent
from app.ai.services.caption_grounding import (
    build_grounded_fallback_caption,
    check_caption_grounding,
)
from app.ai.services.response_validator import ResponseValidator, ValidationContext


LOCKED_OUTFIT = (
    {"name": "White Polka-Dot Jacket", "category": "Top", "color": "white"},
    {"name": "Cream Skirt", "category": "Skirt", "color": "cream"},
    {"name": "Black Heels", "category": "Shoes", "color": "black"},
)


class TestCaptionGrounding:
    """Garment mention extraction and locked-outfit comparison."""

    def test_grounded_caption_passes(self) -> None:
        result = check_caption_grounding(
            "I'd go with this look — the jacket and skirt feel polished, finished with the heels.",
            LOCKED_OUTFIT,
        )
        assert result.is_grounded is True
        assert result.violations == ()

    def test_invented_dress_is_rejected(self) -> None:
        result = check_caption_grounding(
            "The casual summer dress feels effortless and perfect for the weekend.",
            LOCKED_OUTFIT,
        )
        assert result.is_grounded is False
        assert "dress" in result.violations

    def test_invented_sneakers_are_rejected(self) -> None:
        result = check_caption_grounding(
            "The casual summer dress and sneakers combo is easy and relaxed.",
            LOCKED_OUTFIT,
        )
        assert result.is_grounded is False
        assert "dress" in result.violations
        assert "sneaker" in result.violations

    def test_invented_jeans_and_boots_are_rejected(self) -> None:
        result = check_caption_grounding(
            "Dark jeans with boots would keep this look grounded.",
            LOCKED_OUTFIT,
        )
        assert result.is_grounded is False
        assert "jean" in result.violations
        assert "boot" in result.violations

    @pytest.mark.parametrize(
        "caption",
        [
            "This dress feels perfect for dinner.",
            "Easy sneakers for a relaxed weekend.",
            "Dark jeans keep the look grounded.",
            "Leather boots finish this beautifully.",
        ],
    )
    def test_locked_top_skirt_heels_rejects_invented_garments(self, caption: str) -> None:
        locked = (
            {"name": "Silk Blouse", "category": "Top", "color": "ivory"},
            {"name": "Cream Skirt", "category": "Skirt", "color": "cream"},
            {"name": "Black Heels", "category": "Shoes", "color": "black"},
        )
        result = check_caption_grounding(caption, locked)
        assert result.is_grounded is False
        assert result.violations

    def test_fallback_caption_uses_only_locked_item_names(self) -> None:
        caption = build_grounded_fallback_caption(LOCKED_OUTFIT, occasion="dinner")
        result = check_caption_grounding(caption, LOCKED_OUTFIT)
        assert result.is_grounded is True
        assert "White Polka-Dot Jacket" in caption
        assert "Cream Skirt" in caption
        assert "Black Heels" in caption


class TestResponseValidatorCaptionGrounding:
    """Validator flags ungrounded captions for regeneration."""

    def test_validator_flags_ungrounded_locked_outfit_caption(self) -> None:
        validator = ResponseValidator()
        item_ids = (
            UUID("11111111-1111-4111-8111-111111111101"),
            UUID("22222222-2222-4222-8222-222222222222"),
            UUID("33333333-3333-4333-8333-333333333333"),
        )
        payload = {
            "assistant_message": "The casual summer dress and sneakers combo feels easy.",
            "recommended_item_ids": [str(item_id) for item_id in item_ids],
            "recommended_outfit_ids": [],
            "missing_categories": [],
            "shopping_recommendations": [],
            "explanations": [],
            "confidence": 0.9,
        }
        result = validator.validate_and_repair(
            json.dumps(payload),
            ValidationContext(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                allowed_item_ids=frozenset(item_ids),
                allowed_outfit_ids=frozenset(),
                locked_outfit_item_ids=item_ids,
                locked_outfit_items=LOCKED_OUTFIT,
            ),
        )
        assert result.grounding_failed is True
        assert "dress" in result.grounding_violations
        assert "sneaker" in result.grounding_violations