"""Creativity level resolution and scoring behavior."""

from __future__ import annotations

from app.ai.intelligence.schemas import CreativityLevel, ScoreDimension


DEFAULT_CREATIVITY_LEVEL = CreativityLevel.ELEGANT


class CreativityLevelResolver:
    """Resolve creativity level from explicit request or safe defaults."""

    def resolve(self, requested_level: int | None) -> CreativityLevel:
        if requested_level is None:
            return DEFAULT_CREATIVITY_LEVEL
        try:
            return CreativityLevel(requested_level)
        except ValueError:
            return DEFAULT_CREATIVITY_LEVEL

    def evaluate_behavior(
        self,
        *,
        creativity_level: CreativityLevel,
        statement_piece_count: int,
        has_intentional_contrast: bool,
    ) -> ScoreDimension:
        reasons: list[str] = []
        applied_rules: list[str] = []
        warnings: list[str] = []
        score = 6.0 + (creativity_level.value - DEFAULT_CREATIVITY_LEVEL.value) * 0.5

        if creativity_level == CreativityLevel.CONSERVATIVE and statement_piece_count > 1:
            score -= 2.0
            applied_rules.append("conservative_multiple_focal_penalty")
            warnings.append("Conservative styling prefers one quiet focal point at most.")
        elif creativity_level.value <= CreativityLevel.ELEGANT.value and statement_piece_count > 1:
            score -= 1.0
            applied_rules.append("elegant_multiple_focal_penalty")
            warnings.append("Multiple statement pieces increase risk at this creativity level.")

        if creativity_level.value >= CreativityLevel.BOLD.value and has_intentional_contrast:
            score += 1.0
            applied_rules.append("bold_contrast_bonus")
            reasons.append("Bold creativity supports intentional contrast.")

        if creativity_level == CreativityLevel.EDITORIAL and statement_piece_count >= 1:
            score += 0.5
            applied_rules.append("editorial_statement_tolerance")
            reasons.append("Editorial styling can carry a structured statement piece.")

        score = max(0.0, min(10.0, score))
        return ScoreDimension(
            score=round(score, 2),
            confidence=0.8,
            reasons=reasons or [f"Creativity level set to {creativity_level.label}."],
            applied_rules=applied_rules,
            warnings=warnings,
        )

    def max_statement_pieces(self, creativity_level: CreativityLevel) -> int:
        if creativity_level == CreativityLevel.CONSERVATIVE:
            return 1
        if creativity_level == CreativityLevel.ELEGANT:
            return 1
        if creativity_level == CreativityLevel.TRENDY:
            return 2
        return 3
