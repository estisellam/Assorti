"""Tests for request-level color strategy resolution and palette alignment."""

from __future__ import annotations

from uuid import UUID

from app.ai.fashion_intelligence.evaluators.color_theory import ColorTheoryEvaluator
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_intelligence.weights import WeightEngine
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.intelligence.color_harmony import classify_palette_harmony
from app.ai.intelligence.color_strategy import (
    COMPLEMENTARY,
    ColorStrategyResolver,
    SPLIT_COMPLEMENTARY,
    TRIADIC,
    evaluate_palette_alignment,
    enrich_outfit_color_context,
)
from app.ai.intelligence.schemas import CreativityLevel
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_outfit_combination
from app.ai.schemas.wardrobe_context import WardrobeItemContext


def test_color_strategy_resolver_for_colorful_statement_request() -> None:
    resolver = ColorStrategyResolver()
    resolved = resolver.resolve(
        user_message="Build me a bold colorful statement outfit for tonight.",
        occasion="party",
        style="bold",
        creativity_level=CreativityLevel.BOLD,
    )
    assert resolved.emphasis >= 0.7
    assert resolved.strategy in {SPLIT_COMPLEMENTARY, COMPLEMENTARY, TRIADIC}
    assert "color" in resolved.reason.lower() or "bold" in resolved.reason.lower()


def test_color_strategy_resolver_for_office_classic() -> None:
    resolver = ColorStrategyResolver()
    resolved = resolver.resolve(
        user_message="Something polished for the office.",
        occasion="office",
        style="classic",
        creativity_level=CreativityLevel.CONSERVATIVE,
    )
    assert resolved.emphasis <= 0.28
    assert resolved.strategy in {"neutral_accent", "quiet_luxury", "monochromatic"}


def test_classify_palette_harmony_detects_complementary() -> None:
    assert classify_palette_harmony(["navy", "mustard"]) == COMPLEMENTARY


def test_classify_palette_harmony_detects_triadic() -> None:
    assert classify_palette_harmony(["red", "yellow", "blue"]) == TRIADIC


def test_palette_alignment_rewards_matching_strategy() -> None:
    bonus, detected, principles = evaluate_palette_alignment(
        ["navy", "mustard"],
        target_strategy=COMPLEMENTARY,
        emphasis=0.85,
    )
    assert detected == COMPLEMENTARY
    assert bonus >= 3.0
    assert principles


def test_palette_alignment_penalizes_neutral_for_color_forward_request() -> None:
    bonus, _, _ = evaluate_palette_alignment(
        ["black", "white", "grey"],
        target_strategy=TRIADIC,
        emphasis=0.85,
    )
    assert bonus < 0


def test_color_theory_evaluator_uses_strategy_context() -> None:
    evaluator = ColorTheoryEvaluator()
    candidate = OutfitCandidateBrief(
        candidate_index=0,
        item_ids=[UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")],
        engine_score=0.8,
        items=[
            {
                "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
                "name": "Blazer",
                "category": "Jacket",
                "color": "navy",
            },
            {
                "id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                "name": "Skirt",
                "category": "Skirt",
                "color": "mustard",
            },
        ],
    )
    focused = evaluator.evaluate(
        candidate,
        CandidateEvaluationContext(
            color_strategy=COMPLEMENTARY,
            color_emphasis=0.85,
        ),
    )
    neutral = evaluator.evaluate(
        candidate,
        CandidateEvaluationContext(
            color_strategy="quiet_luxury",
            color_emphasis=0.2,
        ),
    )
    assert focused.score >= neutral.score


def test_weight_engine_boosts_color_for_high_emphasis() -> None:
    engine = WeightEngine()
    office_low = engine.resolve_profile("office", "classic", color_emphasis=0.2)
    statement_high = engine.resolve_profile("party", "bold", color_emphasis=0.85)
    assert statement_high.weights["color_harmony"] > office_low.weights["color_harmony"]


def test_score_outfit_combination_prefers_aligned_palette() -> None:
    complementary_items = (
        WardrobeItemContext(
            id=UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
            name="Navy Blazer",
            category="Jacket",
            color="navy",
        ),
        WardrobeItemContext(
            id=UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
            name="Mustard Skirt",
            category="Skirt",
            color="mustard",
        ),
    )
    neutral_items = (
        WardrobeItemContext(
            id=UUID("cccccccc-cccc-4ccc-8ccc-cccccccccc01"),
            name="Black Top",
            category="Top",
            color="black",
        ),
        WardrobeItemContext(
            id=UUID("dddddddd-dddd-4ddd-8ddd-dddddddddd01"),
            name="Grey Trousers",
            category="Bottom",
            color="grey",
        ),
    )
    context = OutfitScoringContext(
        style="colorful",
        creativity_level=5,
        color_strategy=COMPLEMENTARY,
        color_emphasis=0.88,
    )
    complementary_score = score_outfit_combination(complementary_items, context)
    neutral_score = score_outfit_combination(neutral_items, context)
    assert complementary_score > neutral_score


def test_enrich_outfit_color_context_returns_verified_explanation() -> None:
    detected, explanation, goals = enrich_outfit_color_context(
        colors=["navy", "mustard"],
        target_strategy=COMPLEMENTARY,
        emphasis=0.8,
        creativity_level=CreativityLevel.BOLD,
    )
    assert detected == COMPLEMENTARY
    assert explanation is not None
    assert "complementary" in explanation.lower()
    assert goals
