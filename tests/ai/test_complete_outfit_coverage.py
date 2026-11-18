"""Tests for complete-outfit request coverage and trace behavior."""

from uuid import UUID

import pytest

from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.recommendation.outfit_completeness import is_complete_outfit_request
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints, parse_user_outfit_constraints
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex


def _item(uid: str, category: str, name: str, color: str = "navy") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(uid),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


class TestCompleteOutfitCoverage:
    """Complete outfit requests must see footwear even when filtered out of context."""

    def test_complete_outfit_message_is_detected(self) -> None:
        message = "Help me build a complete outfit from my wardrobe today."
        assert is_complete_outfit_request(message)
        constraints = parse_user_outfit_constraints(message, wardrobe_items=[])
        assert constraints.require_complete_outfit is True

    def test_complete_outfit_fails_without_footwear_in_engine(self) -> None:
        message = "Help me build a complete outfit from my wardrobe today."
        constraints = parse_user_outfit_constraints(message, wardrobe_items=[])
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
                _item("11111111-1111-4111-8111-111111111103", "Dresses", "Red Dress", "red"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion=None,
            season=None,
            style=None,
            user_constraints=constraints,
            limit=3,
        )
        assert not candidates
        diagnostics = engine.last_diagnostics
        assert diagnostics is not None
        assert diagnostics.primary_failure_reason(require_footwear=True) == "missing_footwear"

    def test_complete_outfit_succeeds_when_shoes_are_in_wardrobe_index(self) -> None:
        message = "Help me build a complete outfit from my wardrobe today."
        constraints = parse_user_outfit_constraints(message, wardrobe_items=[])
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=4),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
                _item("11111111-1111-4111-8111-111111111103", "Dresses", "Red Dress", "red"),
            ],
        )
        wardrobe_index = WardrobeIndex(
            user_id=UUID("99999999-9999-4999-8999-999999999999"),
            version_token="test",
            garments=(
                IndexedGarment(
                    item=_item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                    bucket="top",
                ),
                IndexedGarment(
                    item=_item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
                    bucket="bottom",
                ),
                IndexedGarment(
                    item=_item("11111111-1111-4111-8111-111111111103", "Dresses", "Red Dress", "red"),
                    bucket="dress",
                ),
                IndexedGarment(
                    item=_item("11111111-1111-4111-8111-111111111104", "Shoes", "Nude Loafers", "nude"),
                    bucket="shoe",
                ),
            ),
            total_items=4,
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion=None,
            season=None,
            style=None,
            user_constraints=constraints,
            wardrobe_index=wardrobe_index,
            limit=3,
        )
        assert candidates
        assert all(
            UUID("11111111-1111-4111-8111-111111111104") in candidate.item_ids
            for candidate in candidates
        )

    def test_initial_outfit_includes_footwear_when_shoes_exist(self) -> None:
        shoe_id = UUID("22222222-2222-4222-8222-222222222204")
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("22222222-2222-4222-8222-222222222201", "Tops", "White Blouse", "white"),
                _item("22222222-2222-4222-8222-222222222202", "Trousers", "Black Pants", "black"),
                _item(str(shoe_id), "Shoes", "Nude Loafers", "nude"),
            ],
        )

        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="work",
            season="autumn",
            style="classic",
            limit=5,
        )

        assert candidates
        assert all(shoe_id in candidate.item_ids for candidate in candidates)
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.compromise_reasons == ()

    def test_initial_dress_outfit_includes_footwear_when_shoes_exist(self) -> None:
        shoe_id = UUID("33333333-3333-4333-8333-333333333304")
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=2),
            wardrobe_items=[
                _item("33333333-3333-4333-8333-333333333301", "Dresses", "Red Dress", "red"),
                _item(str(shoe_id), "Shoes", "Nude Loafers", "nude"),
            ],
        )

        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="party",
            season="summer",
            style="classic",
            limit=5,
        )

        assert candidates
        assert all(shoe_id in candidate.item_ids for candidate in candidates)

    def test_no_heels_requires_flat_footwear_not_missing_footwear_compromise(self) -> None:
        sneaker_id = UUID("44444444-4444-4444-8444-444444444405")
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=4),
            wardrobe_items=[
                _item("44444444-4444-4444-8444-444444444401", "Tops", "White Blouse", "white"),
                _item("44444444-4444-4444-8444-444444444402", "Trousers", "Black Pants", "black"),
                _item("44444444-4444-4444-8444-444444444404", "Heels", "Black Heels", "black"),
                _item(str(sneaker_id), "Sneakers", "White Sneakers", "white"),
            ],
        )

        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="work",
            season="autumn",
            style="classic",
            user_constraints=UserOutfitConstraints(no_heels=True),
            limit=5,
        )

        assert candidates
        assert all(sneaker_id in candidate.item_ids for candidate in candidates)
        for candidate in candidates:
            pieces = [item for item in wardrobe.wardrobe_items if item.id in candidate.item_ids]
            shoe_names = [
                item.name
                for item in pieces
                if engine_bucket(item.category, item.name, metadata=item.fashion_metadata) == "shoe"
            ]
            assert shoe_names == ["White Sneakers"]

    def test_no_heels_with_only_heels_returns_gap_not_shoeless_success(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("55555555-5555-4555-8555-555555555501", "Tops", "White Blouse", "white"),
                _item("55555555-5555-4555-8555-555555555502", "Trousers", "Black Pants", "black"),
                _item("55555555-5555-4555-8555-555555555504", "Heels", "Black Heels", "black"),
            ],
        )

        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="work",
            season="autumn",
            style="classic",
            user_constraints=UserOutfitConstraints(no_heels=True),
            limit=5,
        )

        assert not candidates
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.failure_reason == "no_non_heel_footwear"

    def test_school_request_does_not_imply_no_heels_with_heels_only(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("66666666-6666-4666-8666-666666666601", "Tops", "White Blouse", "white"),
                _item("66666666-6666-4666-8666-666666666602", "Trousers", "Black Pants", "black"),
                _item("66666666-6666-4666-8666-666666666604", "Heels", "Black Heels", "black"),
            ],
        )
        constraints = parse_user_outfit_constraints("Please build me a look for school", wardrobe_items=[])

        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="school",
            season=None,
            style=None,
            user_constraints=constraints,
            limit=5,
        )

        assert constraints.no_heels is False
        assert candidates
        assert all(UUID("66666666-6666-4666-8666-666666666604") in candidate.item_ids for candidate in candidates)

    def test_no_heels_false_allows_heels_with_heels_only(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("77777777-7777-4777-8777-777777777701", "Tops", "White Blouse", "white"),
                _item("77777777-7777-4777-8777-777777777702", "Trousers", "Black Pants", "black"),
                _item("77777777-7777-4777-8777-777777777704", "Heels", "Black Heels", "black"),
            ],
        )

        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="school",
            season=None,
            style=None,
            user_constraints=UserOutfitConstraints(no_heels=False),
            limit=5,
        )

        assert candidates
        assert all(UUID("77777777-7777-4777-8777-777777777704") in candidate.item_ids for candidate in candidates)

    def test_engine_records_candidate_traces(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants"),
                _item("11111111-1111-4111-8111-111111111103", "Shoes", "Nude Loafers"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="work",
            season="autumn",
            style="classic",
            limit=3,
        )
        assert engine.last_candidate_traces
        assert any(trace.accepted for trace in engine.last_candidate_traces)
