"""Versatility and capsule wardrobe evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import build_result, item_colors, item_styles
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.wardrobe_intelligence.goal_effects import (
    apply_goal_effects_to_versatility,
    wardrobe_utility_notes,
)


class VersatilityEvaluator:
    module_id = "versatility"
    name = "Versatility"
    dimension_key = "versatility"

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        colors = item_colors(candidate)
        styles = item_styles(candidate)
        principles: list[str] = ["Wardrobe reusability", "Mix & match potential"]
        notes: list[str] = []
        score = 7.2

        if any(color in {"black", "navy", "white", "beige", "cream", "gray", "grey"} for color in colors):
            principles.append("Capsule compatibility")
            score += 1.0

        if len(set(colors)) <= 3:
            score += 0.6

        if styles and len(set(styles)) == 1:
            score += 0.5

        if len(candidate.items) >= 4:
            score -= 0.3

        analysis = context.wardrobe_analysis
        if analysis is not None:
            candidate_ids = {str(item_id) for item_id in candidate.item_ids}
            if candidate_ids & set(analysis.versatile_garment_ids):
                score += 0.6
                principles.append("High-versatility garments")
                notes.append(
                    "This outfit combines wardrobe pieces with strong existing mix-and-match potential."
                )
            if candidate_ids & set(analysis.underused_garment_ids):
                score -= 0.4
                principles.append("Underused garment risk")
                notes.append(
                    "One or more selected pieces currently have limited compatible combinations in the wardrobe."
                )

        score, principles, notes = apply_goal_effects_to_versatility(
            candidate=candidate,
            goal_profile=context.goal_profile,
            wardrobe_analysis=analysis,
            base_score=score,
            principles=principles,
            notes=notes,
        )
        notes.extend(
            wardrobe_utility_notes(candidate=candidate, wardrobe_analysis=analysis)
        )

        explanation = (
            " ".join(dict.fromkeys(notes))
            if notes
            else "The outfit's mix-and-match potential within a capsule wardrobe was assessed."
        )
        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=0.72 if analysis is not None else 0.7,
            principles=principles,
            explanation=explanation,
        )
