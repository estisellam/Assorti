"""Wardrobe balance knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext


class WardrobeBalanceModule:
    """Versatility and wardrobe utility."""

    module_id = "wardrobe_balance"
    name = "Wardrobe Balance"

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        return [
            AppliedFashionPrinciple(
                module_id=self.module_id,
                principle="Versatile composition",
            )
        ]

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        return (
            "Consider versatility and whether the outfit makes good use of the user's wardrobe "
            "without relying on redundant or overly niche pieces."
        )
