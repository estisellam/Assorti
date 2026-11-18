"""Season and weather evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import build_result, item_materials
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief


class SeasonEvaluator:
    module_id = "season"
    name = "Seasonal Dressing"
    dimension_key = "season"

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        season = (context.season or "").lower()
        materials = item_materials(candidate)
        principles: list[str] = []
        score = 7.0

        if not season:
            return build_result(
                module_id=self.module_id,
                name=self.name,
                score=7.0,
                confidence=0.5,
                principles=["Season suitability"],
                explanation="No target season was specified.",
            )

        principles.append(season.title())
        if season in {"summer", "spring"}:
            if any(material in {"linen", "cotton", "silk"} for material in materials):
                score += 1.5
            if "layered_look" in candidate.rationale_tags or "semantic_layered_look" in candidate.rationale_tags:
                score -= 0.4
        if season in {"winter", "autumn"}:
            if any(material in {"wool", "cashmere", "leather"} for material in materials):
                score += 1.5
            if "layered_look" in candidate.rationale_tags or "semantic_layered_look" in candidate.rationale_tags:
                principles.append("Layer suitability")
                score += 0.8

        for item in candidate.items:
            item_season = str(item.get("season") or "").lower()
            if season and item_season and season in item_season:
                principles.append("Temperature suitability")
                score += 0.4
                break

        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=0.78,
            principles=principles,
            explanation="Seasonal fabric and layering suitability were evaluated.",
        )
