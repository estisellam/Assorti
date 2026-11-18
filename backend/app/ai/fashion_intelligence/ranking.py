"""Rank outfit candidates using fashion intelligence as the primary signal."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.fashion_intelligence.schemas import FashionEvaluationReport
from app.ai.recommendation.engine import OutfitCandidate


@dataclass(frozen=True)
class RankedOutfitCandidate:
    """One outfit candidate with a composite quality score."""

    candidate_index: int
    quality_score: float
    intelligence_score: float
    engine_score: float


class OutfitQualityRanker:
    """Combine fashion intelligence and engine scores into one quality ranking."""

    INTELLIGENCE_WEIGHT: float = 0.75
    ENGINE_WEIGHT: float = 0.25

    def rank(
        self,
        *,
        candidates: list[OutfitCandidate],
        evaluation_reports: list[FashionEvaluationReport],
    ) -> list[RankedOutfitCandidate]:
        """Return candidates ordered by composite styling quality."""
        reports_by_index = {
            report.candidate_index: report for report in evaluation_reports
        }
        ranked: list[RankedOutfitCandidate] = []
        for index, candidate in enumerate(candidates):
            report = reports_by_index.get(index)
            intelligence_score = (
                report.overall_score if report is not None else candidate.score * 10.0
            )
            quality_score = round(
                intelligence_score * self.INTELLIGENCE_WEIGHT
                + candidate.score * 10.0 * self.ENGINE_WEIGHT,
                3,
            )
            ranked.append(
                RankedOutfitCandidate(
                    candidate_index=index,
                    quality_score=quality_score,
                    intelligence_score=intelligence_score,
                    engine_score=candidate.score,
                )
            )
        ranked.sort(
            key=lambda entry: (entry.quality_score, entry.intelligence_score, entry.engine_score),
            reverse=True,
        )
        return ranked

    def select_winner_index(
        self,
        *,
        candidates: list[OutfitCandidate],
        evaluation_reports: list[FashionEvaluationReport],
    ) -> int:
        """Return the index of the highest-quality outfit candidate."""
        if not candidates:
            raise ValueError("At least one outfit candidate is required.")
        if not evaluation_reports:
            return max(range(len(candidates)), key=lambda index: candidates[index].score)
        return self.rank(candidates=candidates, evaluation_reports=evaluation_reports)[0].candidate_index
