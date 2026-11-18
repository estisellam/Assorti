"""Tests for fashion intelligence quality ranking and selection."""

from uuid import uuid4

from app.ai.fashion_intelligence.ranking import OutfitQualityRanker
from app.ai.fashion_intelligence.schemas import DimensionScores, FashionEvaluationReport
from app.ai.fashion_intelligence.selection import resolve_outfit_selection
from app.ai.recommendation.engine import OutfitCandidate


def _candidate(score: float, index: int = 0) -> OutfitCandidate:
    return OutfitCandidate(
        item_ids=(uuid4(),),
        score=score,
        rationale_tags=(f"candidate-{index}",),
    )


def _report(candidate_index: int, overall_score: float, engine_score: float) -> FashionEvaluationReport:
    return FashionEvaluationReport(
        candidate_index=candidate_index,
        item_ids=[uuid4()],
        engine_score=engine_score,
        dimension_scores=DimensionScores(color_harmony=overall_score),
        overall_score=overall_score,
        module_results=[],
        applied_principles=[],
        weight_profile="default",
    )


class TestOutfitQualityRanker:
    """Fashion intelligence is the primary ranking signal."""

    def test_ranker_prefers_higher_intelligence_score(self) -> None:
        ranker = OutfitQualityRanker()
        candidates = [_candidate(0.88, 0), _candidate(0.92, 1)]
        reports = [
            _report(0, 8.8, 0.88),
            _report(1, 7.4, 0.92),
        ]
        ranked = ranker.rank(candidates=candidates, evaluation_reports=reports)
        assert ranked[0].candidate_index == 0
        assert ranked[0].quality_score > ranked[1].quality_score

    def test_selection_uses_ranker(self) -> None:
        candidates = [_candidate(0.70, 0), _candidate(0.95, 1)]
        reports = [
            _report(0, 8.6, 0.70),
            _report(1, 7.0, 0.95),
        ]
        decision = resolve_outfit_selection(
            candidates=candidates,
            evaluation_reports=reports,
        )
        assert decision.skip_llm is True
        assert decision.reason == "fashion_intelligence_ranker"
        assert decision.selected_candidate_index == 0
