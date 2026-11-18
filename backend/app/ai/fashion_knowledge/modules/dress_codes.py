"""Dress code knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext
from app.ai.style_knowledge.provider import StyleKnowledgeProvider


class DressCodesModule:
    """Formal dress code alignment."""

    module_id = "dress_codes"
    name = "Dress Codes"

    def __init__(self, style_knowledge_provider: StyleKnowledgeProvider | None = None) -> None:
        self._provider = style_knowledge_provider or StyleKnowledgeProvider()

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        if not context.occasion:
            return []
        occasion = context.occasion.lower()
        for code in self._provider.get_dress_codes():
            if occasion in code.id.lower() or occasion in code.name.lower():
                return [
                    AppliedFashionPrinciple(
                        module_id=self.module_id,
                        principle=code.name,
                    )
                ]
        return []

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        codes = self._provider.get_dress_codes()[:3]
        snippets = [f"{code.name}: {code.guidance}" for code in codes if code.guidance]
        return "Dress code guidance. " + " ".join(snippets)
