"""Base contract for fashion evaluator modules."""

from __future__ import annotations

from typing import Protocol

from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext, ModuleEvaluationResult
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief


class FashionEvaluator(Protocol):
    """Independent evaluator that produces measurable fashion signals."""

    module_id: str
    name: str
    dimension_key: str

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ) -> ModuleEvaluationResult:
        """Evaluate one outfit candidate and return a scored module result."""
