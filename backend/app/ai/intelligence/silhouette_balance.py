"""Silhouette balance and contrast evaluation."""

from __future__ import annotations

from app.ai.intelligence.schemas import CreativityLevel, ScoreDimension

CONTRAST_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("oversized", "slim", "oversized vs slim proportion play"),
    ("tailored", "flowing", "structured vs soft contrast"),
    ("sporty", "tailored", "relaxed vs polished contrast"),
)


class SilhouetteBalanceEvaluator:
    """Evaluate silhouette balance and intentional contrast."""

    def evaluate(
        self,
        silhouettes: list[str | None],
        *,
        creativity_level: CreativityLevel,
    ) -> tuple[ScoreDimension, str | None]:
        present = [silhouette for silhouette in silhouettes if silhouette]
        if not present:
            return (
                ScoreDimension(
                    score=6.0,
                    confidence=0.3,
                    missing_data=["silhouette", "fit"],
                    reasons=["Silhouette data is unavailable; category-only inference is limited."],
                ),
                None,
            )

        unique = list(dict.fromkeys(present))
        reasons: list[str] = []
        applied_rules: list[str] = []
        warnings: list[str] = []
        relationship: str | None = None
        score = 6.5

        for left, right, label in CONTRAST_PAIRS:
            if left in unique and right in unique:
                score += 1.0 if creativity_level.value >= CreativityLevel.TRENDY.value else 0.25
                applied_rules.append(f"silhouette_contrast:{left}:{right}")
                reasons.append(label.capitalize() + ".")
                relationship = label
                if creativity_level == CreativityLevel.CONSERVATIVE:
                    warnings.append("Strong silhouette contrast may read less conservative.")

        if len(unique) == 1:
            score += 0.5
            applied_rules.append("silhouette_cohesion_bonus")
            reasons.append("Silhouette direction is cohesive across selected pieces.")

        if len(unique) > 3:
            score -= 1.0
            applied_rules.append("silhouette_fragmentation_penalty")
            warnings.append("Too many competing silhouettes can reduce coherence.")

        score = max(0.0, min(10.0, score))
        return (
            ScoreDimension(
                score=round(score, 2),
                confidence=0.5,
                reasons=reasons or ["Silhouette balance is acceptable with limited metadata."],
                applied_rules=applied_rules,
                warnings=warnings,
                missing_data=["fit", "silhouette"],
            ),
            relationship,
        )
