"""Proportion and composition evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import build_result, item_categories
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief


class ProportionEvaluator:
    module_id = "proportion"
    name = "Proportion & Composition"
    dimension_key = "composition"

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        categories = item_categories(candidate)
        principles: list[str] = []
        score = 6.8

        has_dress = any("dress" in category for category in categories)
        has_top = any(any(token in category for token in ("top", "shirt", "blouse", "knit")) for category in categories)
        has_bottom = any(any(token in category for token in ("trouser", "pant", "skirt", "bottom")) for category in categories)
        has_outer = any(any(token in category for token in ("blazer", "jacket", "coat")) for category in categories)

        if has_dress:
            principles.extend(["Balanced silhouette", "Visual balance"])
            score += 1.5
        elif has_top and has_bottom:
            principles.extend(["Top vs bottom balance", "Visual balance"])
            score += 1.8
        else:
            score -= 0.5

        if has_outer:
            principles.append("Layering structure")
            score += 0.6

        if len(candidate.items) <= 3:
            principles.append("Statement distribution")
            score += 0.5

        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=0.72,
            principles=principles or ["Visual balance"],
            explanation="Silhouette and garment distribution create a composed look.",
        )
