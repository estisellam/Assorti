"""Editorial impact and color creativity scoring."""

from __future__ import annotations

from app.ai.intelligence.schemas import ColorCompositionMode, CreativityLevel, ScoreDimension


class EditorialScoringEvaluator:
    """Score editorial impact and color creativity for advanced styling modes."""

    def evaluate_color_creativity(
        self,
        *,
        creativity_level: CreativityLevel,
        color_mode: str,
        color_harmony_score: float,
        has_intentional_contrast: bool,
        statement_piece_count: int,
        theatrical_requested: bool = False,
    ) -> ScoreDimension:
        reasons: list[str] = []
        applied_rules: list[str] = []
        warnings: list[str] = []
        score = 4.0 + creativity_level.value

        mode_bonuses = {
            ColorCompositionMode.CLASSIC_HARMONY: 0.0,
            ColorCompositionMode.ELEGANT_CONTRAST: 1.0,
            ColorCompositionMode.JAPANESE_HARMONY: 1.25,
            ColorCompositionMode.EDITORIAL_COLOR_BLOCKING: 2.0,
            ColorCompositionMode.AVANT_GARDE: 2.5,
        }
        score += mode_bonuses.get(color_mode, 0.0)
        applied_rules.append(f"color_mode:{color_mode}")

        if has_intentional_contrast:
            score += 0.75
            applied_rules.append("intentional_color_contrast_bonus")
            reasons.append("Intentional contrast supports color creativity.")

        if statement_piece_count == 1:
            score += 0.5
            applied_rules.append("single_accent_hierarchy_bonus")
            reasons.append("One accent creates clear color hierarchy.")

        if creativity_level.value >= CreativityLevel.BOLD.value:
            score += 0.5
            reasons.append("Bold-or-editorial creativity permits stronger color decisions.")

        if color_mode == ColorCompositionMode.AVANT_GARDE and not theatrical_requested:
            if creativity_level.value < CreativityLevel.EDITORIAL.value:
                score -= 1.5
                warnings.append("Avant-garde color mode requires editorial creativity or explicit request.")
                applied_rules.append("avant_garde_guardrail")

        if color_mode in {
            ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
            ColorCompositionMode.AVANT_GARDE,
        }:
            reasons.append(
                f"Color creativity reflects {color_mode.replace('_', ' ')} direction."
            )
        else:
            reasons.append("Color creativity stays within refined harmony boundaries.")

        score = max(0.0, min(10.0, round(score, 2)))
        harmony_factor = min(1.0, color_harmony_score / 10.0)
        confidence = round(0.55 + harmony_factor * 0.25, 2)

        return ScoreDimension(
            score=score,
            confidence=confidence,
            reasons=reasons,
            applied_rules=applied_rules,
            warnings=warnings,
        )

    def evaluate_editorial_impact(
        self,
        *,
        creativity_level: CreativityLevel,
        color_mode: str,
        silhouette_score: float,
        texture_score: float,
        statement_piece_count: int,
        has_intentional_contrast: bool,
    ) -> ScoreDimension:
        if creativity_level.value < CreativityLevel.BOLD.value:
            return ScoreDimension(
                score=round(max(3.0, creativity_level.value + 2.0), 2),
                confidence=0.6,
                reasons=["Editorial impact is intentionally restrained below bold creativity."],
                applied_rules=["editorial_impact_restrained"],
            )

        reasons: list[str] = []
        applied_rules: list[str] = []
        warnings: list[str] = []
        score = 5.0 + (creativity_level.value - CreativityLevel.BOLD.value) * 1.5

        score += silhouette_score * 0.15
        score += texture_score * 0.15
        applied_rules.append("silhouette_texture_editorial_weight")

        if statement_piece_count == 1:
            score += 1.0
            applied_rules.append("focal_hierarchy_bonus")
            reasons.append("Single focal piece supports editorial storytelling.")
        elif statement_piece_count > 2:
            score -= 1.0
            warnings.append("Multiple focal pieces can reduce editorial clarity.")
            applied_rules.append("focal_fragmentation_penalty")

        if has_intentional_contrast:
            score += 0.75
            applied_rules.append("editorial_contrast_bonus")
            reasons.append("Silhouette or texture contrast adds editorial impact.")

        if color_mode in {
            ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
            ColorCompositionMode.AVANT_GARDE,
        }:
            score += 0.75
            applied_rules.append("editorial_color_mode_bonus")
            reasons.append("Color mode prioritizes visual impact over safe matching.")

        if creativity_level == CreativityLevel.EDITORIAL:
            reasons.append(
                "Optimize for visual impact, rhythm, and storytelling rather than safe color matching."
            )

        score = max(0.0, min(10.0, round(score, 2)))
        return ScoreDimension(
            score=score,
            confidence=0.72,
            reasons=reasons or ["Editorial impact evaluated from available styling signals."],
            applied_rules=applied_rules,
            warnings=warnings,
        )

    @staticmethod
    def build_editorial_guidance(
        *,
        creativity_level: CreativityLevel,
        color_mode: str,
        styling_category: str,
        theatrical_requested: bool,
    ) -> list[str]:
        guidance = [
            f"Present this look as {styling_category} styling.",
            f"Active color mode: {color_mode.replace('_', ' ')}.",
        ]
        if creativity_level.value >= CreativityLevel.BOLD.value:
            guidance.extend(
                [
                    "Prioritize visual impact, focal hierarchy, and fashion storytelling over safe matching.",
                    "If the look breaks a classic rule, explain why the unconventional choice still works.",
                    "Remain wearable and intentional; avoid random or costume-like combinations.",
                ]
            )
        if color_mode == ColorCompositionMode.JAPANESE_HARMONY:
            guidance.append(
                "Reference layered muted tones, seasonal balance, or asymmetry only when supported by the brief."
            )
        if color_mode == ColorCompositionMode.AVANT_GARDE and not theatrical_requested:
            guidance.append(
                "Keep avant-garde choices controlled and coherent; do not drift into clownish combinations."
            )
        return guidance

    @staticmethod
    def build_response_style(*, intent_value: str, creativity_level: CreativityLevel) -> list[str]:
        base = [
            "Text like a luxury stylist, not an AI assistant.",
            "1-3 short sentences; maximum about 80 words unless the user asked for detail.",
            "Warm, confident, human — never robotic.",
            "No bullet lists unless the user requested them.",
            "Do not say 'Based on the information provided' or 'As an AI'.",
            "Do not explain every styling rule unless the user asks why.",
            "Occasional personality is welcome: 'I love this combination.', 'Let's make this a little more interesting.'",
        ]
        if intent_value == "outfit_recommendation":
            base.extend(
                [
                    "Backend selects items; you write 1-2 short editorial sentences only.",
                    "If an outfit image/card is shown first, caption briefly — do not re-describe the entire look.",
                ]
            )
        elif intent_value == "shopping_recommendation":
            base.append("One verdict and one short reason — like texting advice, not a product review essay.")
        elif intent_value == "wardrobe_analysis":
            base.append("One overall take in plain language; skip the long report format.")
        elif intent_value == "item_evaluation":
            base.append("Buy, Skip, or Consider — then one concise sentence.")
        elif intent_value == "style_question":
            base.append("Answer the question directly in one or two natural sentences.")
        if creativity_level.value >= CreativityLevel.BOLD.value:
            base.append("You may name the vibe (Classic, Elegant, Bold, Editorial) in passing — one phrase, not a lecture.")
        return base
