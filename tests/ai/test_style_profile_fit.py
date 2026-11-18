"""Tests for style profile fit scoring."""

from uuid import uuid4

from app.ai.fashion_intelligence.evaluators.style_theory import StyleTheoryEvaluator
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item
from app.ai.recommendation.outfit_request_state import OutfitRequestStateMachine
from app.ai.recommendation.style_profile_fit import (
    assess_style_wardrobe_coverage,
    score_garment_style_fit,
)
from app.ai.schemas.garment_metadata import GarmentFashionMetadata, ScoredValue
from app.ai.schemas.wardrobe_context import WardrobeItemContext


def _item(
    *,
    name: str,
    category: str,
    color: str,
    metadata: GarmentFashionMetadata | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=uuid4(),
        name=name,
        category=category,
        color=color,
        tags=[],
        fashion_metadata=metadata,
    )


class TestStyleExtraction:
    def test_boho_vacation_request_extracts_style_and_occasion(self) -> None:
        message = (
            "I'd love a boho-inspired outfit for a vacation. "
            "Please create the look using only the pieces already in my wardrobe."
        )
        state = OutfitRequestStateMachine.apply_current_message(
            OutfitRequestStateMachine.build_from_history([]),
            message,
        )
        assert state.style == "boho"
        assert state.occasion == "vacation"


class TestStyleProfileFitScoring:
    def test_boho_garment_scores_higher_than_office_blouse(self) -> None:
        boho_skirt = _item(
            name="Rust Linen Maxi Skirt",
            category="Skirts",
            color="rust",
            metadata=GarmentFashionMetadata(
                material="linen",
                fit="flowing",
                style_profiles=[ScoredValue(value="boho", confidence=0.9)],
            ),
        )
        office_blouse = _item(
            name="White Structured Blouse",
            category="Blouses",
            color="white",
            metadata=GarmentFashionMetadata(
                material="cotton",
                fit="tailored",
                style_profiles=[ScoredValue(value="business", confidence=0.85)],
            ),
        )
        boho_score = score_garment_style_fit(boho_skirt, "boho").score
        office_score = score_garment_style_fit(office_blouse, "boho").score
        assert boho_score > office_score

    def test_unknown_metadata_does_not_count_as_boho_match(self) -> None:
        unknown = _item(
            name="Red Skirt",
            category="Skirts",
            color="red",
            metadata=GarmentFashionMetadata(material="polyester"),
        )
        assert score_garment_style_fit(unknown, "boho").score < 1.5

    def test_item_scorer_prefers_boho_garment_for_boho_request(self) -> None:
        boho_skirt = _item(
            name="Crochet Maxi Skirt",
            category="Skirts",
            color="cream",
            metadata=GarmentFashionMetadata(
                material="crochet",
                fit="flowing",
                style_profiles=[ScoredValue(value="boho", confidence=0.92)],
            ),
        )
        red_skirt = _item(
            name="Red Pencil Skirt",
            category="Skirts",
            color="red",
            metadata=GarmentFashionMetadata(
                material="polyester",
                fit="fitted",
                style_profiles=[ScoredValue(value="classic", confidence=0.8)],
            ),
        )
        context = OutfitScoringContext(style="boho", occasion="vacation")
        assert score_item(boho_skirt, context) > score_item(red_skirt, context)

    def test_style_theory_evaluator_penalizes_off_style_candidate(self) -> None:
        evaluator = StyleTheoryEvaluator()
        classic_id = uuid4()
        boho_id_one = uuid4()
        boho_id_two = uuid4()
        candidate = OutfitCandidateBrief(
            candidate_index=0,
            item_ids=[classic_id, uuid4()],
            engine_score=0.8,
            items=[
                {
                    "name": "White Blouse",
                    "category": "Blouses",
                    "color": "white",
                    "material": "cotton",
                    "style": "classic",
                    "style_profiles": "classic",
                },
                {
                    "name": "Red Skirt",
                    "category": "Skirts",
                    "color": "red",
                    "material": "polyester",
                    "style": "classic",
                    "style_profiles": "classic",
                },
            ],
        )
        boho_result = evaluator.evaluate(
            candidate,
            CandidateEvaluationContext(style="boho", occasion="vacation"),
        )
        boho_candidate = OutfitCandidateBrief(
            candidate_index=1,
            item_ids=[boho_id_one, boho_id_two],
            engine_score=0.75,
            items=[
                {
                    "name": "Rust Linen Maxi Skirt",
                    "category": "Skirts",
                    "color": "rust",
                    "material": "linen",
                    "style": "boho",
                    "style_profiles": "boho",
                    "fit": "flowing",
                },
                {
                    "name": "Cream Crochet Top",
                    "category": "Tops",
                    "color": "cream",
                    "material": "crochet",
                    "style": "boho",
                    "style_profiles": "boho",
                },
            ],
        )
        boho_candidate_result = evaluator.evaluate(
            boho_candidate,
            CandidateEvaluationContext(style="boho", occasion="vacation"),
        )
        assert boho_candidate_result.score > boho_result.score


class TestStyleWardrobeCoverage:
    def test_limited_boho_wardrobe_is_detected(self) -> None:
        items = [
            _item(name="White Blouse", category="Blouses", color="white"),
            _item(name="Red Skirt", category="Skirts", color="red"),
            _item(name="Gold Bag", category="Bags", color="gold"),
        ]
        assessment = assess_style_wardrobe_coverage(style_id="boho", wardrobe_items=items)
        assert assessment is not None
        assert assessment.is_limited is True
        assert assessment.strong_matches == 0
