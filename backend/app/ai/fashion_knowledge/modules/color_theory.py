"""Color theory knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext
from app.ai.style_knowledge.provider import StyleKnowledgeProvider


class ColorTheoryModule:
    """Color harmony and palette theory."""

    module_id = "color_theory"
    name = "Color Theory"

    def __init__(self, style_knowledge_provider: StyleKnowledgeProvider | None = None) -> None:
        self._provider = style_knowledge_provider or StyleKnowledgeProvider()

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        principles: list[AppliedFashionPrinciple] = []
        colors = [color.lower() for color in context.candidate_colors if color]
        if len(set(colors)) <= 2:
            principles.append(
                AppliedFashionPrinciple(
                    module_id=self.module_id,
                    principle="Cohesive color palette",
                )
            )
        if any(color in {"black", "white", "beige", "cream", "navy", "gray", "grey"} for color in colors):
            principles.append(
                AppliedFashionPrinciple(
                    module_id=self.module_id,
                    principle="Neutral anchor colors",
                )
            )
        for harmony in self._provider.get_color_harmonies():
            harmony_colors = {entry.lower() for entry in harmony.colors}
            if harmony_colors.intersection(colors):
                principles.append(
                    AppliedFashionPrinciple(
                        module_id=self.module_id,
                        principle=harmony.name,
                    )
                )
                break
        return principles

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        harmonies = self._provider.get_color_harmonies()[:3]
        lines = [
            "Evaluate color harmony, contrast, and palette cohesion.",
            "Prefer balanced palettes with one focal color and supporting neutrals.",
        ]
        if context.style and "minimal" in context.style.lower():
            lines.append("Minimalist requests favor restrained, tonal palettes.")
        for harmony in harmonies:
            lines.append(f"- {harmony.name}: {harmony.guidance}".strip())
        return " ".join(lines)
