"""Occasion rules knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext


class OccasionRulesModule:
    """Occasion appropriateness and context fit."""

    module_id = "occasion_rules"
    name = "Occasion Rules"

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        if not context.occasion:
            return []
        normalized = context.occasion.lower().replace("_", " ")
        label = normalized.title()
        return [
            AppliedFashionPrinciple(
                module_id=self.module_id,
                principle=f"{label} appropriate",
            )
        ]

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        occasion = context.occasion or "general"
        return (
            f"Evaluate occasion appropriateness for {occasion}. "
            "Reject outfits that feel underdressed or overdressed for the context."
        )
