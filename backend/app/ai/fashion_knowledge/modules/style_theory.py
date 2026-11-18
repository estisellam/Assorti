"""Style theory knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext
from app.ai.style_knowledge.provider import StyleKnowledgeProvider


class StyleTheoryModule:
    """Style profile alignment and aesthetic coherence."""

    module_id = "style_theory"
    name = "Style Theory"

    def __init__(self, style_knowledge_provider: StyleKnowledgeProvider | None = None) -> None:
        self._provider = style_knowledge_provider or StyleKnowledgeProvider()

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        principles: list[AppliedFashionPrinciple] = []
        if context.style:
            profile = self._provider.get_style_profile(context.style)
            if profile is not None:
                principles.append(
                    AppliedFashionPrinciple(
                        module_id=self.module_id,
                        principle=profile.name,
                    )
                )
        styles = {entry.lower() for entry in context.candidate_styles if entry}
        if len(styles) <= 1 and styles:
            principles.append(
                AppliedFashionPrinciple(
                    module_id=self.module_id,
                    principle="Consistent style direction",
                )
            )
        return principles

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        profile = self._provider.get_style_profile(context.style) if context.style else None
        if profile is None:
            return (
                "Evaluate whether all pieces share a coherent style identity. "
                "Reject outfits that mix conflicting aesthetics."
            )
        guidelines = "; ".join(profile.styling_guidelines[:3])
        return (
            f"Target style: {profile.name}. {profile.description} "
            f"Guidelines: {guidelines}"
        )
