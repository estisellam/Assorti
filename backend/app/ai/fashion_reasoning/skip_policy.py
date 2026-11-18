"""Decide when deterministic outfit scoring is sufficient without an LLM pass."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.fashion_intelligence.schemas import FashionEvaluationReport
from app.ai.fashion_reasoning.schemas import FashionReasoningResult
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints

MIN_TOP_ENGINE_SCORE = 0.72
MIN_ENGINE_SCORE_GAP = 0.10
MIN_TOP_INTELLIGENCE_SCORE = 7.0
MIN_INTELLIGENCE_SCORE_GAP = 1.25


@dataclass(frozen=True)
class DeterministicSelectionDecision:
    """Outcome of evaluating whether to skip the fashion reasoning LLM."""

    skip_llm: bool
    reason: str
    selected_candidate_index: int = 0


def build_deterministic_reasoning_result(
    *,
    candidates: list[OutfitCandidate],
    evaluation_reports: list[FashionEvaluationReport],
    selected_candidate_index: int,
) -> FashionReasoningResult:
    """Build a structured reasoning result without calling the reasoning LLM."""
    if not candidates:
        raise ValueError("At least one outfit candidate is required.")

    bounded_index = min(max(selected_candidate_index, 0), len(candidates) - 1)
    winner = candidates[bounded_index]
    report = next(
        (
            entry
            for entry in evaluation_reports
            if entry.candidate_index == bounded_index
        ),
        None,
    )
    confidence_base = winner.score
    if report is not None:
        confidence_base = max(confidence_base, report.overall_score / 10.0)
    if report is not None and report.applied_principles:
        explanation = f"{report.applied_principles[0].principle} guided this combination."
    else:
        explanation = "Selected from your wardrobe."
    return FashionReasoningResult(
        winning_item_ids=tuple(winner.item_ids),
        confidence=min(0.95, max(0.7, confidence_base)),
        applied_principles=report.applied_principles[:5] if report is not None else [],
        short_explanation=explanation,
        rejected_candidate_indexes=[
            index for index in range(len(candidates)) if index != bounded_index
        ],
        selected_candidate_index=bounded_index,
        intelligence_overall_score=report.overall_score if report is not None else None,
    )


def should_skip_fashion_reasoning_llm(
    *,
    candidates: list[OutfitCandidate],
    evaluation_reports: list[FashionEvaluationReport],
    user_constraints: UserOutfitConstraints,
) -> DeterministicSelectionDecision:
    """Return True when the outfit engine already has a clear winning candidate."""
    if len(candidates) <= 1:
        return DeterministicSelectionDecision(
            skip_llm=True,
            reason="single_candidate",
            selected_candidate_index=0,
        )

    if user_constraints.requested_colors:
        return DeterministicSelectionDecision(
            skip_llm=False,
            reason="requested_color_requires_review",
        )

    if user_constraints.locked_item_ids or user_constraints.required_item_ids:
        return DeterministicSelectionDecision(
            skip_llm=False,
            reason="hard_constraints_require_review",
        )

    if user_constraints.surprise_mode or user_constraints.creative_exploration:
        return DeterministicSelectionDecision(
            skip_llm=False,
            reason="creative_exploration_requested",
        )

    refinement = user_constraints.refinement
    if refinement is not None and refinement.refinement_kind == "different":
        return DeterministicSelectionDecision(
            skip_llm=False,
            reason="different_look_refinement",
        )

    ranked_candidates = sorted(candidates, key=lambda candidate: candidate.score, reverse=True)
    top_engine = ranked_candidates[0]
    second_engine = ranked_candidates[1]
    engine_gap = top_engine.score - second_engine.score
    if top_engine.score < MIN_TOP_ENGINE_SCORE or engine_gap < MIN_ENGINE_SCORE_GAP:
        return DeterministicSelectionDecision(
            skip_llm=False,
            reason="engine_scores_not_decisive",
        )

    if evaluation_reports:
        ranked_reports = sorted(
            evaluation_reports,
            key=lambda report: report.overall_score,
            reverse=True,
        )
        top_report = ranked_reports[0]
        second_report = ranked_reports[1] if len(ranked_reports) > 1 else None
        intelligence_gap = (
            top_report.overall_score - second_report.overall_score
            if second_report is not None
            else MIN_INTELLIGENCE_SCORE_GAP
        )
        if (
            top_report.overall_score < MIN_TOP_INTELLIGENCE_SCORE
            or intelligence_gap < MIN_INTELLIGENCE_SCORE_GAP
        ):
            return DeterministicSelectionDecision(
                skip_llm=False,
                reason="intelligence_scores_not_decisive",
            )
        selected_index = top_report.candidate_index
    else:
        selected_index = candidates.index(top_engine)

    return DeterministicSelectionDecision(
        skip_llm=True,
        reason="high_confidence_engine_winner",
        selected_candidate_index=selected_index,
    )
