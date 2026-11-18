"""Texture and material evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import (
    build_result,
    fabrics_from_context,
    item_materials,
)
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief

_HEAVY = frozenset({"wool", "leather", "denim", "cashmere"})
_LIGHT = frozenset({"silk", "linen", "cotton", "chiffon"})


class TextureEvaluator:
    module_id = "texture"
    name = "Texture Harmony"
    dimension_key = "texture"

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        materials = item_materials(candidate)
        principles: list[str] = []
        score = 6.5
        season = (context.season or "").lower()

        if not materials:
            return build_result(
                module_id=self.module_id,
                name=self.name,
                score=5.5,
                confidence=0.45,
                principles=["Material compatibility"],
                explanation="Limited material metadata available.",
            )

        unique = set(materials)
        if len(unique) >= 2:
            principles.append("Texture contrast")
            score += 1.2
        else:
            principles.append("Texture harmony")
            score += 0.8

        heavy = any(material in _HEAVY for material in materials)
        light = any(material in _LIGHT for material in materials)
        if heavy and light:
            principles.append("Fabric weight balance")
            score += 1.0
        if season in {"summer", "spring"} and light:
            principles.append("Seasonal fabric suitability")
            score += 0.8
        if season in {"winter", "autumn"} and heavy:
            principles.append("Seasonal fabric suitability")
            score += 0.8

        for fabric in fabrics_from_context(context):
            if season and season in {entry.lower() for entry in fabric.seasons}:
                score += 0.4
                principles.append(f"{fabric.name} seasonal fit")
            for material in materials:
                pairings = {entry.lower() for entry in fabric.texture_pairings}
                if material in pairings or any(token in material for token in pairings):
                    score += 0.5
                    principles.append(f"{fabric.name} pairing")

        if "layered_look" in candidate.rationale_tags or "semantic_layered_look" in candidate.rationale_tags:
            principles.append("Layering quality")
            score += 0.7

        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=0.75,
            principles=principles,
            explanation="Material pairing supports tactile depth without clashing weights.",
        )
