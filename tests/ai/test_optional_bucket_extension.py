"""Tests for generic optional-bucket outfit candidate generation."""

from uuid import UUID

from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _item(uid: str, category: str, name: str, color: str = "navy") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(uid),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


class TestOptionalBucketExtension:
    """Optional buckets extend core candidates through the generic pipeline."""

    def test_engine_can_add_bag_to_core_outfit(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=4),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
                _item("11111111-1111-4111-8111-111111111103", "Loafers", "Beige Loafers", "beige"),
                _item("11111111-1111-4111-8111-111111111104", "Handbags", "Tan Tote", "tan"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="work",
            season="autumn",
            style="classic",
            limit=12,
        )
        assert candidates
        with_bag = [
            candidate
            for candidate in candidates
            if UUID("11111111-1111-4111-8111-111111111104") in candidate.item_ids
        ]
        assert with_bag
        assert any("with_bag" in candidate.rationale_tags for candidate in with_bag)
        diagnostics = engine.last_diagnostics
        assert diagnostics is not None
        assert diagnostics.bucket_counts.get("bag", 0) == 1

    def test_engine_classifies_accessory_buckets_in_diagnostics(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Scarves", "Wool Scarf", "grey"),
                _item("11111111-1111-4111-8111-111111111102", "Hats", "Fedora", "black"),
                _item("11111111-1111-4111-8111-111111111103", "Watches", "Steel Watch", "silver"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion=None,
            season=None,
            style=None,
            limit=1,
        )
        diagnostics = engine.last_diagnostics
        assert diagnostics is not None
        assert diagnostics.bucket_counts.get("scarf") == 1
        assert diagnostics.bucket_counts.get("hat") == 1
        assert diagnostics.bucket_counts.get("watch") == 1
        assert diagnostics.bucket_counts.get("other", 0) == 0
