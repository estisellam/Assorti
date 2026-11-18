"""Seasonal dressing knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext
from app.ai.style_knowledge.provider import StyleKnowledgeProvider


class SeasonalDressingModule:
    """Season and temperature suitability."""

    module_id = "seasonal_dressing"
    name = "Seasonal Dressing"

    def __init__(self, style_knowledge_provider: StyleKnowledgeProvider | None = None) -> None:
        self._provider = style_knowledge_provider or StyleKnowledgeProvider()

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        if not context.season:
            return []
        return [
            AppliedFashionPrinciple(
                module_id=self.module_id,
                principle=f"{context.season.title()} suitability",
            )
        ]

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        season = (context.season or "").lower()
        rules = self._provider.get_seasonal_rules()
        matched = next(
            (rule for rule in rules if season and season in rule.id.lower()),
            rules[0] if rules else None,
        )
        if matched is None:
            return "Evaluate whether fabrics and layers match the requested season."
        return f"Season: {matched.name}. {matched.guidance}"
