"""Luxury styling knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext


class LuxuryStylingModule:
    """Quiet luxury, elegance, and refinement."""

    module_id = "luxury_styling"
    name = "Luxury Styling"

    _LUXURY_STYLES = frozenset(
        {
            "quiet_luxury",
            "quiet luxury",
            "old_money",
            "old money",
            "parisian_chic",
            "parisian chic",
            "elegant",
        }
    )

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        style = (context.style or "").lower().replace("_", " ")
        if style in self._LUXURY_STYLES or any(
            entry.lower().replace("_", " ") in self._LUXURY_STYLES
            for entry in context.candidate_styles
        ):
            return [
                AppliedFashionPrinciple(
                    module_id=self.module_id,
                    principle="Quiet luxury restraint",
                )
            ]
        return []

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        return (
            "Assess elegance, refinement, and quiet luxury. Prefer understated combinations "
            "with impeccable balance over loud or trend-heavy looks unless creativity is high."
        )
