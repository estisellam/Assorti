"""Tests for outfit engine score normalization."""

from uuid import UUID

import pytest
from pydantic import ValidationError

from app.ai.fashion_reasoning.candidate_builder import build_candidate_briefs
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.outfit_engine_scoring import (
    OUTFIT_ENGINE_RAW_SCORE_CEILING,
    normalize_outfit_engine_score,
)
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


class TestOutfitEngineScoreNormalization:
    """Engine scores are normalized to [0, 1] before schema validation."""

    def test_normalize_maps_strong_raw_average_into_unit_range(self) -> None:
        # Previously: (7.698 / 6.0) -> 1.283 and failed validation.
        score = normalize_outfit_engine_score(7.698)
        assert 0.0 <= score <= 1.0
        assert score == round(7.698 / OUTFIT_ENGINE_RAW_SCORE_CEILING, 3)

    def test_normalize_clamps_when_raw_average_exceeds_ceiling(self) -> None:
        # Live iPhone: stacked bonuses produced 18.324 / 18 = 1.018.
        raw = OUTFIT_ENGINE_RAW_SCORE_CEILING + 0.324
        score = normalize_outfit_engine_score(raw)
        assert score == 1.0
        brief = OutfitCandidateBrief(
            candidate_index=0,
            item_ids=[UUID("cccccccc-cccc-4ccc-8ccc-cccccccccc02")],
            engine_score=score,
            items=[{"id": "cccccccc-cccc-4ccc-8ccc-cccccccccc02", "name": "Top", "category": "Top"}],
        )
        assert brief.engine_score == 1.0

    def test_personalization_can_push_raw_over_ceiling_then_normalize(self) -> None:
        personal = 0.36
        raw_without = OUTFIT_ENGINE_RAW_SCORE_CEILING - 0.2
        assert normalize_outfit_engine_score(raw_without) < 1.0
        assert normalize_outfit_engine_score(raw_without + personal) == 1.0

    def test_normalize_applies_diversity_penalty_before_scaling(self) -> None:
        score = normalize_outfit_engine_score(9.0, penalty=1.5)
        assert score == round((9.0 - 1.5) / OUTFIT_ENGINE_RAW_SCORE_CEILING, 3)

    def test_outfit_candidate_brief_accepts_normalized_engine_score(self) -> None:
        item_id = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccc01")
        brief = OutfitCandidateBrief(
            candidate_index=0,
            item_ids=[item_id],
            engine_score=normalize_outfit_engine_score(7.698),
            items=[{"id": str(item_id), "name": "Top", "category": "Top", "color": "navy"}],
        )
        assert brief.engine_score <= 1.0

    def test_candidate_builder_preserves_engine_score_without_clamping(self) -> None:
        item_id = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddd01")
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=1),
            wardrobe_items=[
                WardrobeItemContext(
                    id=item_id,
                    name="Silk Blouse",
                    category="Top",
                    color="navy",
                )
            ],
        )
        normalized = normalize_outfit_engine_score(7.698)
        briefs = build_candidate_briefs(
            candidates=[
                OutfitCandidate(
                    item_ids=(item_id,),
                    score=normalized,
                    rationale_tags=("classic_combination",),
                )
            ],
            wardrobe_context=wardrobe,
        )
        assert len(briefs) == 1
        assert briefs[0].engine_score == normalized

    def test_rule_based_engine_scores_stay_within_schema_bounds(self) -> None:
        top_id = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeee01")
        bottom_id = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeee02")
        shoe_id = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeee03")
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                WardrobeItemContext(
                    id=top_id,
                    name="Silk Blouse",
                    category="Top",
                    color="navy",
                    season="summer",
                    occasion="casual",
                    tags=["quiet_luxury"],
                ),
                WardrobeItemContext(
                    id=bottom_id,
                    name="Beige Chinos",
                    category="Trousers",
                    color="beige",
                    season="summer",
                    occasion="casual",
                ),
                WardrobeItemContext(
                    id=shoe_id,
                    name="White Sneakers",
                    category="Sneakers",
                    color="white",
                    season="summer",
                    occasion="casual",
                ),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="casual",
            season="summer",
            style="quiet_luxury",
            limit=5,
        )
        assert candidates
        briefs = build_candidate_briefs(candidates=candidates, wardrobe_context=wardrobe)
        for brief in briefs:
            assert 0.0 <= brief.engine_score <= 1.0

    def test_raw_score_above_one_fails_schema_validation(self) -> None:
        item_id = UUID("ffffffff-ffff-4fff-8fff-fffffffffff1")
        with pytest.raises(ValidationError):
            OutfitCandidateBrief(
                candidate_index=0,
                item_ids=[item_id],
                engine_score=1.283,
                items=[{"id": str(item_id), "name": "Top", "category": "Top", "color": "navy"}],
            )
