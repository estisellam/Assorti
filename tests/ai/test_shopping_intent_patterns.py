"""Tests for general shopping intent detection."""

from app.ai.recommendation.shopping_intent_patterns import is_general_wardrobe_shopping_request


class TestShoppingIntentPatterns:
    def test_detects_general_wardrobe_shopping_requests(self) -> None:
        assert is_general_wardrobe_shopping_request(
            "What should I buy next to improve my wardrobe balance?"
        )
        assert is_general_wardrobe_shopping_request("How can I improve my wardrobe?")
        assert is_general_wardrobe_shopping_request("What is missing from my wardrobe?")
        assert is_general_wardrobe_shopping_request("general")

    def test_category_specific_requests_are_not_general(self) -> None:
        assert not is_general_wardrobe_shopping_request("Help me buy shoes.")
        assert not is_general_wardrobe_shopping_request("I need a blazer for work.")

    def test_occasion_only_requests_are_not_general(self) -> None:
        assert not is_general_wardrobe_shopping_request("I need something for a wedding.")
