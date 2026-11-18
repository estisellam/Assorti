"""Tests for item evaluation intent patterns."""

from app.ai.recommendation.item_evaluation_intent_patterns import (
    has_item_evaluation_input,
    is_item_evaluation_request,
)
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata


class TestItemEvaluationIntentPatterns:
    def test_detects_match_this_item_request(self) -> None:
        assert is_item_evaluation_request(
            "Help me evaluate how a new clothing item would fit my wardrobe."
        )

    def test_requires_metadata_for_analysis(self) -> None:
        assert has_item_evaluation_input(None) is False
        assert has_item_evaluation_input(
            ItemEvaluationMetadata(category="Tops", color="white")
        )
