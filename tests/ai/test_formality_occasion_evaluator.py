"""Regression tests for metadata-driven occasion/formality scoring."""

from uuid import UUID

from app.ai.fashion_intelligence.evaluators.occasion import OccasionEvaluator
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief


def _brief(index: int, items: list[dict[str, str]]) -> OutfitCandidateBrief:
    return OutfitCandidateBrief(
        candidate_index=index,
        item_ids=[UUID(f"11111111-1111-4111-8111-11111111110{index}")],
        engine_score=0.8,
        items=items,
    )


def test_wedding_penalizes_low_formality_casual_knitwear_from_metadata() -> None:
    context = CandidateEvaluationContext(occasion="wedding")
    evaluator = OccasionEvaluator()
    dress_and_heels = _brief(
        1,
        [
            {"name": "White Dress", "category": "Dress", "formality_score": "8"},
            {"name": "Red Heels", "category": "Heels", "formality_score": "8"},
        ],
    )
    with_casual_sweater = _brief(
        2,
        [
            {"name": "White Dress", "category": "Dress", "formality_score": "8"},
            {"name": "Olive Knit Sweater", "category": "Knitwear", "subcategory": "sweater", "texture": "knit", "style_profiles": "casual", "formality_score": "3"},
            {"name": "Red Heels", "category": "Heels", "formality_score": "8"},
        ],
    )

    formal_result = evaluator.evaluate(dress_and_heels, context)
    sweater_result = evaluator.evaluate(with_casual_sweater, context)

    assert sweater_result.score < formal_result.score
    assert any(
        "Formal occasion mismatch" in principle.principle
        for principle in sweater_result.applied_principles
    )
