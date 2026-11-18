"""Material pairing knowledge module."""

from __future__ import annotations

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext


class MaterialPairingModule:
    """Material compatibility and luxury feel."""

    module_id = "material_pairing"
    name = "Material Pairing"

    _LUXURY = frozenset({"silk", "cashmere", "wool", "leather", "satin", "linen"})
    _CASUAL = frozenset({"cotton", "denim", "jersey", "knit"})

    def relevant_principles(self, context: KnowledgeEvaluationContext) -> list[AppliedFashionPrinciple]:
        materials = {entry.lower() for entry in context.candidate_materials if entry}
        if materials.intersection(self._LUXURY):
            return [
                AppliedFashionPrinciple(
                    module_id=self.module_id,
                    principle="Elevated material mix",
                )
            ]
        return []

    def guidance(self, context: KnowledgeEvaluationContext) -> str:
        return (
            "Assess whether materials feel compatible in weight and formality. "
            "Luxury styling favors quality natural fibers and avoids clashing fabric weights."
        )
