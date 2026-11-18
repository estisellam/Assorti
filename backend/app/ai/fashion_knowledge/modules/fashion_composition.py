"""Fashion composition knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext
from app.ai.style_knowledge.provider import StyleKnowledgeProvider


class FashionCompositionModule:
    """Silhouette, proportion, and outfit composition."""

    module_id = "fashion_composition"
    name = "Fashion Composition"

    def __init__(self, style_knowledge_provider: StyleKnowledgeProvider | None = None) -> None:
        self._provider = style_knowledge_provider or StyleKnowledgeProvider()

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        categories = {entry.lower() for entry in context.candidate_categories if entry}
        principles: list[AppliedFashionPrinciple] = []
        if "dress" in categories or ("top" in categories and "bottom" in categories):
            principles.append(
                AppliedFashionPrinciple(
                    module_id=self.module_id,
                    principle="Balanced silhouette",
                )
            )
        return principles

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        rules = self._provider.get_outfit_composition_rules()[:2]
        snippets = [rule.description for rule in rules if rule.description]
        return (
            "Evaluate visual balance, proportion, and silhouette harmony. "
            + " ".join(snippets)
        )
