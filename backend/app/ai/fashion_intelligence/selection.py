"""Deterministic outfit selection using fashion intelligence ranking."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.ai.fashion_intelligence.ranking import OutfitQualityRanker
from app.ai.fashion_intelligence.schemas import FashionEvaluationReport
from app.ai.fashion_reasoning.schemas import FashionReasoningResult, OutfitCandidateBrief
from app.ai.fashion_reasoning.skip_policy import DeterministicSelectionDecision
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.outfit_validator import validate_exclusive_categories
from app.ai.schemas.wardrobe_context import WardrobeItemContext

_RANKER = OutfitQualityRanker()


@dataclass(frozen=True)
class OutfitSelectionContext:
    """Artifacts produced during outfit selection for downstream explanation."""

    candidates: tuple[OutfitCandidate, ...]
    briefs: tuple[OutfitCandidateBrief, ...]
    evaluation_reports: tuple[FashionEvaluationReport, ...]
    selected_index: int
    reasoning: FashionReasoningResult | None = None


def resolve_outfit_selection(
    *,
    candidates: list[OutfitCandidate],
    evaluation_reports: list[FashionEvaluationReport],
    items_by_id: dict[UUID, WardrobeItemContext] | None = None,
) -> DeterministicSelectionDecision:
    """Select the winning outfit candidate using fashion intelligence ranking.

    Candidates that violate exclusive-category rules are skipped in rank order so
    the next highest-scoring valid outfit wins. Invalid outfits are never sent to
    the LLM for repair.
    """
    ranked = _RANKER.rank(
        candidates=candidates,
        evaluation_reports=evaluation_reports,
    )
    for entry in ranked:
        candidate = candidates[entry.candidate_index]
        if items_by_id is None:
            return DeterministicSelectionDecision(
                skip_llm=True,
                reason="fashion_intelligence_ranker",
                selected_candidate_index=entry.candidate_index,
            )
        pieces = tuple(
            items_by_id[item_id]
            for item_id in candidate.item_ids
            if item_id in items_by_id
        )
        if len(pieces) != len(candidate.item_ids):
            continue
        ok, _ = validate_exclusive_categories(pieces)
        if ok:
            return DeterministicSelectionDecision(
                skip_llm=True,
                reason="fashion_intelligence_ranker",
                selected_candidate_index=entry.candidate_index,
            )
    # Fallback: first ranked index (engine should already have filtered).
    selected_index = ranked[0].candidate_index if ranked else 0
    return DeterministicSelectionDecision(
        skip_llm=True,
        reason="fashion_intelligence_ranker",
        selected_candidate_index=selected_index,
    )
