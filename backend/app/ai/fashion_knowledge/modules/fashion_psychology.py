"""Fashion psychology knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext


class FashionPsychologyModule:
    """Confidence, mood, and statement balance."""

    module_id = "fashion_psychology"
    name = "Fashion Psychology"

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        if context.creativity_level and context.creativity_level >= 4:
            return [
                AppliedFashionPrinciple(
                    module_id=self.module_id,
                    principle="Confident statement balance",
                )
            ]
        return [
            AppliedFashionPrinciple(
                module_id=self.module_id,
                principle="Effortless confidence",
            )
        ]

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        return (
            "Evaluate how the outfit will feel to wear: confidence, ease, and whether "
            "statement pieces are balanced rather than competing for attention."
        )
