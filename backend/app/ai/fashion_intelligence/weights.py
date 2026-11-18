"""Occasion-aware weight profiles for fashion evaluation."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.fashion_intelligence.schemas import DimensionScores


@dataclass(frozen=True)
class WeightProfile:
    """Named weight distribution across evaluation dimensions."""

    profile_id: str
    weights: dict[str, float]

    def normalized(self) -> dict[str, float]:
        total = sum(self.weights.values())
        if total <= 0:
            return {key: 1.0 / len(self.weights) for key in self.weights}
        return {key: value / total for key, value in self.weights.items()}


_DEFAULT = WeightProfile(
    profile_id="default",
    weights={
        "color_harmony": 0.15,
        "style": 0.15,
        "texture": 0.10,
        "composition": 0.10,
        "occasion": 0.15,
        "season": 0.10,
        "versatility": 0.10,
        "balance": 0.10,
        "personalization": 0.05,
    },
)

_WEDDING = WeightProfile(
    profile_id="wedding",
    weights={
        "occasion": 0.35,
        "style": 0.20,
        "color_harmony": 0.20,
        "balance": 0.15,
        "texture": 0.10,
    },
)

_OFFICE = WeightProfile(
    profile_id="office",
    weights={
        "occasion": 0.30,
        "personalization": 0.25,
        "style": 0.20,
        "color_harmony": 0.15,
        "versatility": 0.10,
    },
)

_VACATION = WeightProfile(
    profile_id="vacation",
    weights={
        "personalization": 0.35,
        "season": 0.25,
        "color_harmony": 0.15,
        "style": 0.15,
        "balance": 0.10,
    },
)

_EVENING = WeightProfile(
    profile_id="evening",
    weights={
        "style": 0.25,
        "balance": 0.20,
        "color_harmony": 0.20,
        "occasion": 0.20,
        "texture": 0.15,
    },
)

_PROFILES: dict[str, WeightProfile] = {
    profile.profile_id: profile
    for profile in (_DEFAULT, _WEDDING, _OFFICE, _VACATION, _EVENING)
}


class WeightEngine:
    """Resolve occasion-specific weights and compute overall scores."""

    def resolve_profile(
        self,
        occasion: str | None,
        style: str | None = None,
        *,
        creativity_level: int | None = None,
        color_emphasis: float | None = None,
        preference_signal_strength: float = 0.0,
    ) -> WeightProfile:
        normalized = (occasion or "").lower().replace("_", " ")
        if any(token in normalized for token in ("wedding", "formal event", "cocktail")):
            base = _WEDDING
        elif any(token in normalized for token in ("office", "work", "business")):
            base = _OFFICE
        elif any(token in normalized for token in ("vacation", "travel", "beach")):
            if style:
                base = WeightProfile(
                    profile_id="vacation_styled",
                    weights={
                        "style": 0.28,
                        "season": 0.20,
                        "color_harmony": 0.18,
                        "occasion": 0.12,
                        "personalization": 0.12,
                        "balance": 0.10,
                    },
                )
            else:
                base = _VACATION
        elif any(token in normalized for token in ("evening", "dinner", "date")):
            base = _EVENING
        elif style and "editorial" in style.lower():
            base = WeightProfile(
                profile_id="editorial",
                weights={
                    "style": 0.25,
                    "balance": 0.25,
                    "color_harmony": 0.20,
                    "texture": 0.15,
                    "personalization": 0.15,
                },
            )
        elif style:
            normalized_style = style.lower().replace("-", "_").replace(" ", "_")
            if normalized_style in {"quiet_luxury", "old_money", "minimalist", "classic"}:
                base = WeightProfile(
                    profile_id=normalized_style,
                    weights={
                        "style": 0.22,
                        "balance": 0.18,
                        "occasion": 0.18,
                        "color_harmony": 0.14,
                        "texture": 0.12,
                        "versatility": 0.10,
                        "personalization": 0.06,
                    },
                )
            else:
                base = _DEFAULT
        else:
            base = _DEFAULT
        if (
            creativity_level is None
            and not style
            and color_emphasis is None
            and preference_signal_strength <= 0
        ):
            return base
        return self._adjust_for_preferences(
            base,
            style=style,
            creativity_level=creativity_level,
            color_emphasis=color_emphasis,
            preference_signal_strength=preference_signal_strength,
        )

    def _adjust_for_preferences(
        self,
        profile: WeightProfile,
        *,
        style: str | None,
        creativity_level: int | None,
        color_emphasis: float | None = None,
        preference_signal_strength: float = 0.0,
    ) -> WeightProfile:
        """Shift weights based on conversation preference profile."""
        weights = dict(profile.weights)
        creativity = creativity_level or 3
        if preference_signal_strength >= 0.4:
            boost = 0.12 if preference_signal_strength >= 0.7 else 0.08
            weights["personalization"] = weights.get("personalization", 0.05) + boost
        normalized_style = (style or "").lower().replace("-", "_")

        if creativity >= 5 or normalized_style in {"bold", "editorial", "very_bold", "very_bolder"}:
            weights["balance"] = weights.get("balance", 0.10) + 0.12
            weights["style"] = weights.get("style", 0.15) + 0.14
            weights["color_harmony"] = weights.get("color_harmony", 0.15) + 0.08
            weights["occasion"] = max(0.05, weights.get("occasion", 0.15) - 0.06)
            weights["personalization"] = max(0.02, weights.get("personalization", 0.05) - 0.05)
        elif creativity >= 4:
            weights["balance"] = weights.get("balance", 0.10) + 0.08
            weights["style"] = weights.get("style", 0.15) + 0.08
            weights["color_harmony"] = weights.get("color_harmony", 0.15) + 0.06

        if normalized_style in {"boho", "romantic", "streetwear", "parisian_chic", "old_money", "quiet_luxury"}:
            weights["style"] = weights.get("style", 0.15) + 0.12
            weights["personalization"] = max(0.02, weights.get("personalization", 0.05) - 0.08)
            weights["occasion"] = max(0.05, weights.get("occasion", 0.15) - 0.04)

        if normalized_style == "colorful" or "colorful" in normalized_style:
            weights["color_harmony"] = weights.get("color_harmony", 0.15) + 0.15
            weights["composition"] = weights.get("composition", 0.10) + 0.08
            weights["style"] = weights.get("style", 0.15) + 0.06

        if normalized_style in {"minimal", "minimalist", "quiet_luxury"} or creativity <= 2:
            weights["style"] = weights.get("style", 0.15) + 0.10
            weights["balance"] = weights.get("balance", 0.10) + 0.08
            weights["occasion"] = weights.get("occasion", 0.15) + 0.08
            weights["color_harmony"] = max(0.05, weights.get("color_harmony", 0.15) - 0.06)
            weights["personalization"] = weights.get("personalization", 0.05) + 0.06

        if normalized_style == "classic":
            weights["style"] = weights.get("style", 0.15) + 0.10
            weights["occasion"] = weights.get("occasion", 0.15) + 0.10
            weights["versatility"] = weights.get("versatility", 0.10) + 0.08
            weights["balance"] = weights.get("balance", 0.10) + 0.06

        emphasis = color_emphasis if color_emphasis is not None else 0.35
        if emphasis >= 0.75:
            weights["color_harmony"] = weights.get("color_harmony", 0.15) + 0.28
            weights["composition"] = weights.get("composition", 0.10) + 0.12
            weights["balance"] = weights.get("balance", 0.10) + 0.08
            weights["occasion"] = max(0.05, weights.get("occasion", 0.15) - 0.12)
            weights["personalization"] = max(0.02, weights.get("personalization", 0.05) - 0.04)
        elif emphasis >= 0.55:
            weights["color_harmony"] = weights.get("color_harmony", 0.15) + 0.18
            weights["composition"] = weights.get("composition", 0.10) + 0.08
            weights["occasion"] = max(0.05, weights.get("occasion", 0.15) - 0.06)
        elif emphasis <= 0.25:
            weights["color_harmony"] = max(0.05, weights.get("color_harmony", 0.15) - 0.06)
            weights["occasion"] = weights.get("occasion", 0.15) + 0.06
            weights["style"] = weights.get("style", 0.15) + 0.04

        suffix = f"_c{creativity}"
        if normalized_style:
            suffix = f"_{normalized_style}{suffix}"
        return WeightProfile(profile_id=f"{profile.profile_id}{suffix}", weights=weights)

    def compute_overall(
        self,
        dimensions: DimensionScores,
        profile: WeightProfile,
    ) -> float:
        weights = profile.normalized()
        total = 0.0
        for key, weight in weights.items():
            total += getattr(dimensions, key, 0.0) * weight
        return round(min(10.0, max(0.0, total)), 2)

    def register_profile(self, profile: WeightProfile) -> None:
        """Register or replace a configurable weight profile."""
        _PROFILES[profile.profile_id] = profile

    @staticmethod
    def list_profiles() -> tuple[str, ...]:
        return tuple(_PROFILES.keys())
