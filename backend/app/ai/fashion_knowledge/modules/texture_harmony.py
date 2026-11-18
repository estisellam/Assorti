"""Texture harmony knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext


class TextureHarmonyModule:
    """Texture contrast and tactile balance."""

    module_id = "texture_harmony"
    name = "Texture Harmony"

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        materials = [entry.lower() for entry in context.candidate_materials if entry]
        if len(set(materials)) >= 2:
            return [
                AppliedFashionPrinciple(
                    module_id=self.module_id,
                    principle="Texture contrast",
                )
            ]
        return [
            AppliedFashionPrinciple(
                module_id=self.module_id,
                principle="Unified texture story",
            )
        ]

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        return (
            "Evaluate texture combinations. Strong outfits often pair one refined texture "
            "with one relaxed or tactile texture for visual depth without chaos."
        )
