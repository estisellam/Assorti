"""Deterministic color harmony evaluation."""

from __future__ import annotations

from app.ai.intelligence.color_utils import (
    ANALOGOUS_GROUPS,
    COMPLEMENTARY_PAIRS,
    MONOCHROMATIC_GROUPS,
    RELIABLE_PAIRINGS,
    color_family,
    dominant_color_families,
    is_high_saturation,
    is_neutral,
    is_pastel,
    normalize_colors,
)
from app.ai.intelligence.schemas import ColorCompositionMode, CreativityLevel, ScoreDimension
from app.ai.style_knowledge.schemas import StyleProfile


TRIADIC_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"red", "yellow", "blue"}),
    frozenset({"orange", "green", "purple"}),
    frozenset({"burgundy", "mustard", "navy"}),
    frozenset({"coral", "turquoise", "purple"}),
)

SPLIT_COMPLEMENTARY_GROUPS: tuple[frozenset[str], ...] = (
    frozenset({"blue", "red", "orange"}),
    frozenset({"navy", "rust", "mustard"}),
    frozenset({"green", "red", "burgundy"}),
    frozenset({"purple", "yellow", "orange"}),
    frozenset({"turquoise", "coral", "mustard"}),
)

EARTH_TONE_COLORS: frozenset[str] = frozenset(
    {"beige", "camel", "brown", "taupe", "olive", "rust", "terracotta", "ivory", "khaki"}
)

JEWEL_TONE_COLORS: frozenset[str] = frozenset(
    {"emerald", "sapphire", "ruby", "amethyst", "burgundy", "cobalt", "forest green", "midnight navy"}
)


def classify_palette_harmony(colors: list[str]) -> str | None:
    """Classify the dominant color relationship in a palette."""
    normalized = normalize_colors(colors)
    if not normalized:
        return None

    non_neutral = [color for color in normalized if not is_neutral(color)]
    if not non_neutral:
        return "neutral_accent" if len(normalized) >= 2 else "quiet_luxury"

    if ColorHarmonyEvaluator._is_monochromatic(normalized):
        return "monochromatic"
    if ColorHarmonyEvaluator._is_tetradic(normalized):
        return "tetradic"
    if ColorHarmonyEvaluator._is_triadic(normalized):
        return "triadic"
    if ColorHarmonyEvaluator._is_split_complementary(normalized):
        return "split_complementary"
    if ColorHarmonyEvaluator._has_balanced_complementary(normalized):
        return "complementary"
    if ColorHarmonyEvaluator._is_analogous(normalized):
        return "analogous"

    if all(color in EARTH_TONE_COLORS or is_neutral(color) for color in normalized):
        return "earth_tones"
    if all(is_pastel(color) or is_neutral(color) for color in normalized):
        return "soft_pastels"
    if sum(1 for color in non_neutral if color in JEWEL_TONE_COLORS or is_high_saturation(color)) >= 2:
        return "jewel_tones"

    if len(non_neutral) >= 2 and any(is_high_saturation(color) for color in non_neutral):
        return "editorial_contrast"
    if len(non_neutral) == 1 and any(is_neutral(color) for color in normalized):
        return "neutral_accent"
    return "analogous"


class ColorHarmonyEvaluator:
    """Score palette harmony using application-owned color theory rules."""

    def evaluate(
        self,
        colors: list[str | None],
        *,
        creativity_level: CreativityLevel,
        style_profile: StyleProfile | None = None,
        color_mode: str = ColorCompositionMode.CLASSIC_HARMONY,
    ) -> tuple[ScoreDimension, str | None]:
        normalized = normalize_colors(colors)
        if not normalized:
            return (
                ScoreDimension(
                    score=5.0,
                    confidence=0.2,
                    missing_data=["item_colors"],
                    reasons=["No item colors were available for harmony analysis."],
                ),
                None,
            )

        reasons: list[str] = []
        applied_rules: list[str] = []
        warnings: list[str] = []
        score = 6.0
        relationship: str | None = None

        non_neutral = [color for color in normalized if not is_neutral(color)]
        neutrals = [color for color in normalized if is_neutral(color)]
        families = dominant_color_families(normalized)

        if neutrals:
            score += 1.0
            applied_rules.append("neutral_anchor_bonus")
            reasons.append(
                f"Neutral anchor(s) present ({', '.join(neutrals[:3])}) improve balance."
            )
            relationship = "neutral_anchor"

        if self._is_monochromatic(normalized):
            score += 1.5
            applied_rules.append("monochromatic_bonus")
            reasons.append("Palette reads as monochromatic with tonal variation.")
            relationship = "monochromatic"

        if self._is_analogous(normalized):
            score += 1.0
            applied_rules.append("analogous_bonus")
            reasons.append("Colors sit in an analogous relationship.")
            relationship = relationship or "analogous"

        if self._has_balanced_complementary(normalized):
            score += 0.75
            applied_rules.append("complementary_bonus")
            reasons.append("A balanced complementary contrast is present.")
            relationship = relationship or "complementary"

        if self._has_reliable_pairing(normalized):
            score += 0.5
            applied_rules.append("reliable_pairing_bonus")
            reasons.append("Palette includes a historically reliable pairing.")

        if len(families) > 3:
            penalty = 1.5 if creativity_level.value <= CreativityLevel.TRENDY.value else 0.5
            if color_mode in {
                ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
                ColorCompositionMode.AVANT_GARDE,
            }:
                penalty = 0.25
            score -= penalty
            applied_rules.append("excessive_dominant_color_penalty")
            warnings.append(
                "More than three dominant color families increase visual risk."
            )
            if creativity_level.value >= CreativityLevel.BOLD.value:
                reasons.append(
                    "Higher creativity level tolerates additional dominant colors when balanced."
                )

        if self._has_saturation_conflict(normalized):
            penalty = 2.0 if creativity_level.value <= CreativityLevel.TRENDY.value else 0.75
            if color_mode == ColorCompositionMode.EDITORIAL_COLOR_BLOCKING:
                penalty = 0.25
            elif color_mode == ColorCompositionMode.AVANT_GARDE:
                penalty = 0.0
            elif color_mode == ColorCompositionMode.JAPANESE_HARMONY:
                penalty = 1.0
            score -= penalty
            applied_rules.append("saturation_conflict_penalty")
            warnings.append("Pastel and high-saturation colors compete without clear intent.")
            if creativity_level.value >= CreativityLevel.EDITORIAL.value:
                reasons.append(
                    "Editorial creativity may justify intentional saturation contrast."
                )
                score += 0.5

        if style_profile is not None:
            overlap = [
                color
                for color in normalized
                if any(
                    color == normalize_style_color(profile_color)
                    or profile_color in color
                    for profile_color in style_profile.preferred_colors
                )
            ]
            if overlap:
                score += 0.75
                applied_rules.append("style_palette_compatibility_bonus")
                reasons.append(
                    f"Palette aligns with {style_profile.name} preferences."
                )

        if color_mode == ColorCompositionMode.CLASSIC_HARMONY:
            applied_rules.append("classic_harmony_mode")
            reasons.append("Classic harmony mode favors safe, timeless palette balance.")
        elif color_mode == ColorCompositionMode.ELEGANT_CONTRAST:
            applied_rules.append("elegant_contrast_mode")
            if self._has_balanced_complementary(normalized):
                score += 0.5
                reasons.append("Restrained complementary contrast suits elegant contrast mode.")
        elif color_mode == ColorCompositionMode.EDITORIAL_COLOR_BLOCKING:
            applied_rules.append("editorial_color_blocking_mode")
            score += 0.5
            reasons.append("Editorial color blocking prioritizes hierarchy over safe matching.")
        elif color_mode == ColorCompositionMode.AVANT_GARDE:
            applied_rules.append("avant_garde_color_mode")
            score += 0.25
            reasons.append("Avant-garde mode permits unconventional color relationships when balanced.")

        score = max(0.0, min(10.0, score))
        confidence = 0.85 if normalized else 0.2
        if len(normalized) < 2:
            confidence = 0.55
            warnings.append("Limited color data reduces harmony confidence.")

        return (
            ScoreDimension(
                score=round(score, 2),
                confidence=round(confidence, 2),
                reasons=reasons,
                applied_rules=applied_rules,
                warnings=warnings,
            ),
            relationship,
        )

    @staticmethod
    def _is_monochromatic(colors: list[str]) -> bool:
        if len(colors) < 2:
            return False
        for group in MONOCHROMATIC_GROUPS:
            if all(color in group for color in colors):
                return True
        non_neutral = [color for color in colors if not is_neutral(color)]
        if len(non_neutral) < 2:
            return False
        return len({color_family(color) for color in non_neutral}) <= 1

    @staticmethod
    def _is_triadic(colors: list[str]) -> bool:
        non_neutral = [color for color in colors if not is_neutral(color)]
        color_set = set(non_neutral)
        for group in TRIADIC_GROUPS:
            if sum(1 for color in group if color in color_set) >= 2:
                return True
        return len(non_neutral) >= 3 and len({color_family(color) for color in non_neutral}) >= 3

    @staticmethod
    def _is_split_complementary(colors: list[str]) -> bool:
        non_neutral = [color for color in colors if not is_neutral(color)]
        color_set = set(non_neutral)
        for group in SPLIT_COMPLEMENTARY_GROUPS:
            if sum(1 for color in group if color in color_set) >= 2:
                return True
        return False

    @staticmethod
    def _is_tetradic(colors: list[str]) -> bool:
        non_neutral = [color for color in colors if not is_neutral(color)]
        if len(non_neutral) < 3:
            return False
        complementary_hits = sum(
            1
            for left, right in COMPLEMENTARY_PAIRS
            if left in non_neutral and right in non_neutral
        )
        return complementary_hits >= 2 or len(set(non_neutral)) >= 4

    @staticmethod
    def _is_analogous(colors: list[str]) -> bool:
        non_neutral = [color for color in colors if not is_neutral(color)]
        for group in ANALOGOUS_GROUPS:
            if sum(1 for color in non_neutral if color in group) >= 2:
                return True
        return False

    @staticmethod
    def _has_balanced_complementary(colors: list[str]) -> bool:
        color_set = set(colors)
        for left, right in COMPLEMENTARY_PAIRS:
            if left in color_set and right in color_set:
                return True
        return False

    @staticmethod
    def _has_reliable_pairing(colors: list[str]) -> bool:
        color_set = set(colors)
        for pairing in RELIABLE_PAIRINGS:
            if pairing.issubset(color_set):
                return True
        return False

    @staticmethod
    def _has_saturation_conflict(colors: list[str]) -> bool:
        has_pastel = any(is_pastel(color) for color in colors)
        has_vivid = any(is_high_saturation(color) for color in colors)
        return has_pastel and has_vivid


def normalize_style_color(value: str) -> str:
    from app.ai.intelligence.color_utils import normalize_color

    return normalize_color(value) or value.lower()
