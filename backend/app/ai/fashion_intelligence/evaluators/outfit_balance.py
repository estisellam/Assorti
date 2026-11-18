"""Outfit balance and elegance evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import build_result, item_categories, item_colors
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief


class OutfitBalanceEvaluator:
    module_id = "outfit_balance"
    name = "Outfit Balance"
    dimension_key = "balance"

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        colors = item_colors(candidate)
        categories = item_categories(candidate)
        principles: list[str] = []
        score = 7.0

        if len(set(colors)) <= 3:
            principles.append("Visual weight")
            score += 0.8

        if any("dress" in category for category in categories):
            principles.extend(["Focal point", "Overall elegance"])
            score += 1.2
        else:
            principles.append("Statement piece balance")
            score += 0.9

        creativity = context.creativity_level or 3
        if creativity >= 4 and len(set(colors)) >= 3:
            principles.append("Bold focal point")
            score += 0.5
        elif creativity <= 2 and len(set(colors)) <= 2:
            principles.append("Accessory balance")
            score += 0.5

        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=0.74,
            principles=principles,
            explanation="Visual weight and elegance read as intentionally balanced.",
        )
