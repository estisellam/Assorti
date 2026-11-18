"""Color theory evaluator."""

from __future__ import annotations

from app.ai.fashion_intelligence.evaluators._utils import build_result, item_colors
from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.intelligence.color_harmony import ColorHarmonyEvaluator, classify_palette_harmony
from app.ai.intelligence.color_strategy import evaluate_palette_alignment, strategy_label
from app.ai.intelligence.japanese_color import JapaneseColorEvaluator
from app.ai.intelligence.schemas import CreativityLevel


class ColorTheoryEvaluator:
    module_id = "color_theory"
    name = "Color Theory"
    dimension_key = "color_harmony"

    def __init__(self) -> None:
        self._harmony_evaluator = ColorHarmonyEvaluator()
        self._japanese_color_evaluator = JapaneseColorEvaluator()

    def evaluate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
    ):
        colors = item_colors(candidate)
        principles: list[str] = []
        if not colors:
            return build_result(
                module_id=self.module_id,
                name=self.name,
                score=5.0,
                confidence=0.4,
                principles=["Insufficient color data"],
                explanation="Color metadata is limited for this candidate.",
            )

        creativity = CreativityLevel.from_value(context.creativity_level or 3)
        harmony_score, relationship = self._harmony_evaluator.evaluate(
            colors,
            creativity_level=creativity,
        )
        score = harmony_score.score
        confidence = max(0.55, harmony_score.confidence)
        detected = classify_palette_harmony(colors) or relationship

        if detected:
            principles.append(strategy_label(detected))

        if context.color_strategy:
            alignment_bonus, aligned_relationship, alignment_principles = evaluate_palette_alignment(
                colors,
                target_strategy=context.color_strategy,
                emphasis=context.color_emphasis,
            )
            score = round(min(10.0, max(0.0, score + alignment_bonus)), 2)
            principles.extend(alignment_principles)
            if aligned_relationship and aligned_relationship != detected:
                principles.append(f"Aligned with {strategy_label(context.color_strategy)} intent")

        if context.japanese_color_mode:
            japanese_score, japanese_relationship = self._japanese_color_evaluator.evaluate(
                colors,
                season=context.season,
            )
            blended = round((score * 0.55) + (japanese_score.score * 0.45), 2)
            score = min(10.0, max(score, blended))
            confidence = max(confidence, japanese_score.confidence)
            principles.extend(japanese_score.reasons[:2])
            if japanese_relationship:
                principles.append("Japanese color harmony")

        for reason in harmony_score.reasons[:2]:
            if reason not in principles:
                principles.append(reason.rstrip("."))

        explanation = "Palette cohesion reflects intentional color theory."
        if context.japanese_color_mode:
            explanation = "Palette cohesion reflects Western color theory blended with Japanese harmony."
        elif context.color_strategy and context.color_emphasis >= 0.6:
            explanation = (
                f"Color harmony is weighted heavily toward a "
                f"{strategy_label(context.color_strategy).lower()} direction."
            )

        return build_result(
            module_id=self.module_id,
            name=self.name,
            score=score,
            confidence=confidence,
            principles=principles[:6],
            explanation=explanation,
        )
