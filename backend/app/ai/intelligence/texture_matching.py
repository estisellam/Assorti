"""Texture compatibility evaluation."""

from __future__ import annotations

from app.ai.intelligence.schemas import CreativityLevel, ScoreDimension

TEXTURE_PAIRINGS: dict[frozenset[str], tuple[str, float]] = {
    frozenset({"leather", "cashmere"}): ("luxury contrast", 1.5),
    frozenset({"denim", "silk"}): ("elevated casual contrast", 1.25),
    frozenset({"linen", "knit"}): ("relaxed summer layering", 0.75),
    frozenset({"satin", "wool"}): ("editorial contrast", 1.25),
    frozenset({"leather", "lace"}): ("bold romantic contrast", 1.0),
    frozenset({"suede", "knit"}): ("autumn luxury texture", 1.0),
    frozenset({"denim", "leather"}): ("street luxe texture", 1.0),
    frozenset({"cotton", "wool"}): ("classic layered texture", 0.5),
}


class TextureMatchingEvaluator:
    """Score texture relationships using contextual pairing knowledge."""

    def evaluate(
        self,
        textures: list[str],
        *,
        creativity_level: CreativityLevel,
        season: str | None = None,
    ) -> tuple[ScoreDimension, str | None]:
        unique = list(dict.fromkeys(textures))
        if len(unique) < 2:
            return (
                ScoreDimension(
                    score=6.0,
                    confidence=0.35,
                    missing_data=["material", "inferred_textures"],
                    reasons=["Insufficient texture signals for coordination analysis."],
                ),
                None,
            )

        reasons: list[str] = []
        applied_rules: list[str] = []
        relationship: str | None = None
        score = 6.0

        for index, left in enumerate(unique):
            for right in unique[index + 1 :]:
                key = frozenset({left, right})
                pairing = TEXTURE_PAIRINGS.get(key)
                if pairing is None:
                    continue
                label, bonus = pairing
                score += bonus
                applied_rules.append(f"texture_pair:{left}:{right}")
                reasons.append(f"{left.title()} and {right} create {label}.")
                relationship = label

        if creativity_level.value >= CreativityLevel.BOLD.value and relationship:
            score += 0.25
            applied_rules.append("bold_texture_tolerance")

        if season and season.lower() in {"summer", "spring"} and "wool" in unique and "linen" in unique:
            score += 0.25
            applied_rules.append("seasonal_texture_fit")
            reasons.append("Linen and wool can work across transitional seasons when layered intentionally.")

        score = max(0.0, min(10.0, score))
        confidence = 0.55
        warnings: list[str] = []
        warnings.append("Texture scoring uses category/name inference; material metadata would improve confidence.")

        return (
            ScoreDimension(
                score=round(score, 2),
                confidence=confidence,
                reasons=reasons or ["Texture mix is neutral with limited metadata."],
                applied_rules=applied_rules,
                warnings=warnings,
                missing_data=["material"],
            ),
            relationship,
        )
