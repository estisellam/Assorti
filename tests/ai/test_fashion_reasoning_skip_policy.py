"""Tests for skipping the fashion reasoning LLM on decisive engine scores."""

from uuid import uuid4

from app.ai.fashion_intelligence.schemas import DimensionScores, FashionEvaluationReport
from app.ai.fashion_reasoning.skip_policy import (
    build_deterministic_reasoning_result,
    should_skip_fashion_reasoning_llm,
)
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints


def _candidate(score: float, index: int = 0) -> OutfitCandidate:
    item_id = uuid4()
    return OutfitCandidate(
        item_ids=(item_id,),
        score=score,
        rationale_tags=(f"candidate-{index}",),
    )


def _report(candidate_index: int, overall_score: float) -> FashionEvaluationReport:
    return FashionEvaluationReport(
        candidate_index=candidate_index,
        item_ids=[uuid4()],
        engine_score=overall_score / 10.0,
        dimension_scores=DimensionScores(),
        overall_score=overall_score,
        module_results=[],
        applied_principles=[],
        weight_profile="default",
    )


def test_skip_fashion_reasoning_when_engine_gap_is_decisive() -> None:
    decision = should_skip_fashion_reasoning_llm(
        candidates=[_candidate(0.88, 0), _candidate(0.61, 1)],
        evaluation_reports=[_report(0, 8.4), _report(1, 6.1)],
        user_constraints=UserOutfitConstraints(),
    )

    assert decision.skip_llm is True
    assert decision.reason == "high_confidence_engine_winner"


def test_do_not_skip_fashion_reasoning_for_creative_exploration() -> None:
    decision = should_skip_fashion_reasoning_llm(
        candidates=[_candidate(0.88, 0), _candidate(0.61, 1)],
        evaluation_reports=[_report(0, 8.4), _report(1, 6.1)],
        user_constraints=UserOutfitConstraints(creative_exploration=True),
    )

    assert decision.skip_llm is False
    assert decision.reason == "creative_exploration_requested"


def test_do_not_skip_fashion_reasoning_when_scores_are_close() -> None:
    decision = should_skip_fashion_reasoning_llm(
        candidates=[_candidate(0.74, 0), _candidate(0.70, 1)],
        evaluation_reports=[_report(0, 7.4), _report(1, 7.1)],
        user_constraints=UserOutfitConstraints(),
    )

    assert decision.skip_llm is False


def test_build_deterministic_reasoning_result_uses_top_candidate() -> None:
    candidates = [_candidate(0.88, 0), _candidate(0.61, 1)]
    result = build_deterministic_reasoning_result(
        candidates=candidates,
        evaluation_reports=[_report(0, 8.4), _report(1, 6.1)],
        selected_candidate_index=0,
    )

    assert result.winning_item_ids == candidates[0].item_ids
    assert result.selected_candidate_index == 0
    assert result.rejected_candidate_indexes == [1]
