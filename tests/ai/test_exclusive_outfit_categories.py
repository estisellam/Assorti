"""Regression: exclusive clothing categories never duplicate in one outfit."""

from __future__ import annotations

from collections import Counter
from uuid import UUID

import pytest

from app.ai.fashion_intelligence.schemas import DimensionScores, FashionEvaluationReport
from app.ai.fashion_intelligence.selection import resolve_outfit_selection
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.recommendation.outfit_validator import (
    filter_exclusive_valid_candidates,
    select_first_exclusive_valid_candidate,
    validate_exclusive_categories,
    validate_outfit_structure,
)
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _item(
    uid: str,
    category: str,
    name: str,
    *,
    color: str = "navy",
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(uid),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


TOP = _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", color="white")
SKIRT_A = _item("11111111-1111-4111-8111-111111111102", "Bottoms", "Cream Midi Skirt", color="cream")
SKIRT_B = _item("11111111-1111-4111-8111-111111111103", "Skirts", "Black Pencil Skirt", color="black")
WRAP_SKIRT = _item("11111111-1111-4111-8111-111111111104", "Skirts", "Wrap Skirt", color="beige")
PANTS_A = _item("11111111-1111-4111-8111-111111111105", "Trousers", "Navy Trousers", color="navy")
PANTS_B = _item("11111111-1111-4111-8111-111111111106", "Bottoms", "Black Cigarette Pants", color="black")
DRESS_A = _item("11111111-1111-4111-8111-111111111107", "Dresses", "Silk Dress", color="red")
DRESS_B = _item("11111111-1111-4111-8111-111111111108", "Dresses", "Linen Dress", color="beige")
SHOES = _item("11111111-1111-4111-8111-111111111109", "Shoes", "Nude Heels", color="beige")
BAG = _item("11111111-1111-4111-8111-11111111110a", "Handbags", "Black Tote", color="black")


def _wardrobe(*items: WardrobeItemContext) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
    )


def _assert_exclusive_outfit(pieces: tuple[WardrobeItemContext, ...]) -> None:
    buckets = [engine_bucket(item.category, item.name) for item in pieces]
    counts = Counter(buckets)
    for bucket, count in counts.items():
        if bucket == "jewelry":
            continue
        assert count <= 1, f"duplicate exclusive bucket {bucket}: {buckets}"
    assert not ("dress" in counts and "top" in counts)
    assert not ("dress" in counts and "bottom" in counts)
    ok, reasons = validate_exclusive_categories(pieces)
    assert ok, reasons


class TestExclusiveCategoryValidation:
    """Unit rules for exclusive clothing categories."""

    def test_two_skirts_are_rejected(self) -> None:
        ok, reasons = validate_exclusive_categories((SKIRT_A, SKIRT_B, TOP, SHOES))
        assert not ok
        assert "duplicate_bottoms" in reasons

    def test_two_pants_are_rejected(self) -> None:
        ok, reasons = validate_exclusive_categories((PANTS_A, PANTS_B, TOP, SHOES))
        assert not ok
        assert "duplicate_bottoms" in reasons

    def test_two_dresses_are_rejected(self) -> None:
        ok, reasons = validate_exclusive_categories((DRESS_A, DRESS_B, SHOES))
        assert not ok
        assert "duplicate_dresses" in reasons

    def test_dress_plus_skirt_is_impossible(self) -> None:
        ok, reasons = validate_exclusive_categories((DRESS_A, SKIRT_A, SHOES))
        assert not ok
        assert "dress_with_bottom" in reasons
        assert "conflicting_core_garments" in reasons

    def test_dress_plus_pants_is_impossible(self) -> None:
        ok, reasons = validate_exclusive_categories((DRESS_A, PANTS_A, SHOES))
        assert not ok
        assert "dress_with_bottom" in reasons

    def test_dress_plus_top_is_impossible(self) -> None:
        ok, reasons = validate_exclusive_categories((DRESS_A, TOP, SHOES))
        assert not ok
        assert "dress_with_top" in reasons

    def test_valid_classic_outfit_passes(self) -> None:
        pieces = (TOP, SKIRT_A, SHOES, BAG)
        ok, reasons = validate_exclusive_categories(pieces)
        assert ok, reasons
        valid, struct_reasons = validate_outfit_structure(pieces, require_footwear=True)
        assert valid, struct_reasons

    def test_wrap_skirt_is_classified_as_bottom_not_scarf(self) -> None:
        assert engine_bucket(WRAP_SKIRT.category, WRAP_SKIRT.name) == "bottom"
        ok, reasons = validate_exclusive_categories((TOP, WRAP_SKIRT, SKIRT_A, SHOES))
        assert not ok
        assert "duplicate_bottoms" in reasons


class TestExclusiveCategoryCandidateFiltering:
    """Reject invalid outfits and keep the next highest-scoring valid candidate."""

    def test_filter_skips_duplicate_bottoms_and_keeps_next(self) -> None:
        invalid = OutfitCandidate(
            item_ids=(TOP.id, SKIRT_A.id, SKIRT_B.id, SHOES.id),
            score=9.5,
            rationale_tags=("invalid",),
        )
        valid = OutfitCandidate(
            item_ids=(TOP.id, PANTS_A.id, SHOES.id),
            score=8.0,
            rationale_tags=("valid",),
        )
        items_by_id = {
            item.id: item for item in (TOP, SKIRT_A, SKIRT_B, PANTS_A, SHOES)
        }
        filtered = filter_exclusive_valid_candidates(
            [invalid, valid],
            items_by_id=items_by_id,
        )
        assert filtered == [valid]
        winner = select_first_exclusive_valid_candidate(
            [invalid, valid],
            items_by_id=items_by_id,
        )
        assert winner is not None
        assert winner.item_ids == valid.item_ids

    def test_ranker_skips_invalid_highest_score(self) -> None:
        invalid = OutfitCandidate(
            item_ids=(DRESS_A.id, SKIRT_A.id, SHOES.id),
            score=0.99,
            rationale_tags=("invalid",),
        )
        valid = OutfitCandidate(
            item_ids=(DRESS_A.id, SHOES.id),
            score=0.50,
            rationale_tags=("valid",),
        )
        items_by_id = {DRESS_A.id: DRESS_A, SKIRT_A.id: SKIRT_A, SHOES.id: SHOES}
        reports = [
            FashionEvaluationReport(
                candidate_index=0,
                item_ids=list(invalid.item_ids),
                engine_score=0.99,
                dimension_scores=DimensionScores(color_harmony=9.5),
                overall_score=9.5,
            ),
            FashionEvaluationReport(
                candidate_index=1,
                item_ids=list(valid.item_ids),
                engine_score=0.50,
                dimension_scores=DimensionScores(color_harmony=7.0),
                overall_score=7.0,
            ),
        ]
        decision = resolve_outfit_selection(
            candidates=[invalid, valid],
            evaluation_reports=reports,
            items_by_id=items_by_id,
        )
        assert decision.selected_candidate_index == 1


class TestEngineNeverEmitsExclusiveDuplicates:
    """Rule-based engine finalization must never emit exclusive-category conflicts."""

    def test_two_skirts_never_selected_together(self) -> None:
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(TOP, SKIRT_A, SKIRT_B, WRAP_SKIRT, SHOES),
            occasion="casual",
            season="summer",
            style="classic",
            limit=10,
        )
        assert candidates
        for candidate in candidates:
            pieces = tuple(
                item
                for item in (TOP, SKIRT_A, SKIRT_B, WRAP_SKIRT, SHOES)
                if item.id in candidate.item_ids
            )
            bottoms = [
                item
                for item in pieces
                if engine_bucket(item.category, item.name) == "bottom"
            ]
            assert len(bottoms) <= 1, candidate.item_ids
            _assert_exclusive_outfit(pieces)

    def test_two_pants_never_selected_together(self) -> None:
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(TOP, PANTS_A, PANTS_B, SHOES),
            occasion="work",
            season="autumn",
            style="classic",
            limit=10,
        )
        assert candidates
        for candidate in candidates:
            pieces = tuple(
                item
                for item in (TOP, PANTS_A, PANTS_B, SHOES)
                if item.id in candidate.item_ids
            )
            bottoms = [
                item
                for item in pieces
                if engine_bucket(item.category, item.name) == "bottom"
            ]
            assert len(bottoms) == 1
            _assert_exclusive_outfit(pieces)

    def test_two_dresses_never_selected_together(self) -> None:
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(DRESS_A, DRESS_B, SHOES),
            occasion="evening",
            season="all",
            style="classic",
            limit=10,
        )
        assert candidates
        for candidate in candidates:
            pieces = tuple(
                item
                for item in (DRESS_A, DRESS_B, SHOES)
                if item.id in candidate.item_ids
            )
            dresses = [
                item
                for item in pieces
                if engine_bucket(item.category, item.name) == "dress"
            ]
            assert len(dresses) == 1
            _assert_exclusive_outfit(pieces)

    def test_dress_plus_skirt_never_emitted(self) -> None:
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(DRESS_A, SKIRT_A, TOP, SHOES),
            occasion="wedding",
            season="summer",
            style="elegant",
            limit=10,
        )
        assert candidates
        for candidate in candidates:
            ids = set(candidate.item_ids)
            assert not ({DRESS_A.id, SKIRT_A.id} <= ids)
            pieces = tuple(
                item
                for item in (DRESS_A, SKIRT_A, TOP, SHOES)
                if item.id in candidate.item_ids
            )
            _assert_exclusive_outfit(pieces)

    def test_dress_plus_pants_never_emitted(self) -> None:
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(DRESS_A, PANTS_A, TOP, SHOES),
            occasion="formal",
            season="all",
            style="classic",
            limit=10,
        )
        assert candidates
        for candidate in candidates:
            ids = set(candidate.item_ids)
            assert not ({DRESS_A.id, PANTS_A.id} <= ids)
            pieces = tuple(
                item
                for item in (DRESS_A, PANTS_A, TOP, SHOES)
                if item.id in candidate.item_ids
            )
            _assert_exclusive_outfit(pieces)

    def test_dress_plus_top_never_emitted(self) -> None:
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(DRESS_A, TOP, SHOES),
            occasion="evening",
            season="all",
            style="classic",
            limit=10,
        )
        assert candidates
        for candidate in candidates:
            ids = set(candidate.item_ids)
            assert not ({DRESS_A.id, TOP.id} <= ids)
            pieces = tuple(
                item
                for item in (DRESS_A, TOP, SHOES)
                if item.id in candidate.item_ids
            )
            _assert_exclusive_outfit(pieces)

    def test_every_candidate_has_exactly_one_item_per_exclusive_category(self) -> None:
        engine = RuleBasedOutfitCandidateEngine()
        wardrobe = _wardrobe(
            TOP,
            SKIRT_A,
            SKIRT_B,
            PANTS_A,
            DRESS_A,
            DRESS_B,
            SHOES,
            BAG,
            WRAP_SKIRT,
        )
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="casual",
            season="summer",
            style="classic",
            limit=12,
        )
        assert candidates
        items_by_id = {item.id: item for item in wardrobe.wardrobe_items}
        for candidate in candidates:
            pieces = tuple(items_by_id[item_id] for item_id in candidate.item_ids)
            _assert_exclusive_outfit(pieces)
            # Core silhouette: dress XOR (top+bottom)
            buckets = {engine_bucket(item.category, item.name) for item in pieces}
            if "dress" in buckets:
                assert "top" not in buckets and "bottom" not in buckets
            else:
                assert "top" in buckets and "bottom" in buckets


@pytest.mark.parametrize(
    ("category", "name", "expected"),
    [
        ("Skirts", "Wrap Skirt", "bottom"),
        ("Bottoms", "Pleated Wrap Midi", "bottom"),
        ("Scarves", "Cashmere Wrap", "scarf"),
        ("Bottoms", "Denim Shorts", "bottom"),
    ],
)
def test_apparel_wins_over_accessory_tokens(
    category: str,
    name: str,
    expected: str,
) -> None:
    assert engine_bucket(category, name) == expected
