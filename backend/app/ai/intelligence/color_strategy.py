"""Request-level color strategy resolution and palette alignment scoring."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.intelligence.color_harmony import ColorHarmonyEvaluator, classify_palette_harmony
from app.ai.intelligence.color_utils import (
    is_colorful_garment,
    is_neutral,
    is_pastel,
    normalize_colors,
)
from app.ai.intelligence.creative_request import CreativeRequestAnalysis
from app.ai.intelligence.schemas import ColorCompositionMode, CreativityLevel

# Target color strategies used for ranking and developer diagnostics.
MONOCHROMATIC = "monochromatic"
ANALOGOUS = "analogous"
COMPLEMENTARY = "complementary"
SPLIT_COMPLEMENTARY = "split_complementary"
TRIADIC = "triadic"
TETRADIC = "tetradic"
NEUTRAL_ACCENT = "neutral_accent"
QUIET_LUXURY = "quiet_luxury"
EARTH_TONES = "earth_tones"
SOFT_PASTELS = "soft_pastels"
JEWEL_TONES = "jewel_tones"
EDITORIAL_CONTRAST = "editorial_contrast"

_STRATEGY_LABELS: dict[str, str] = {
    MONOCHROMATIC: "Monochromatic",
    ANALOGOUS: "Analogous",
    COMPLEMENTARY: "Complementary",
    SPLIT_COMPLEMENTARY: "Split Complementary",
    TRIADIC: "Triadic",
    TETRADIC: "Tetradic",
    NEUTRAL_ACCENT: "Neutral + Accent",
    QUIET_LUXURY: "Quiet Luxury Palette",
    EARTH_TONES: "Earth Tone Palette",
    SOFT_PASTELS: "Soft Pastels",
    JEWEL_TONES: "Jewel Tones",
    EDITORIAL_CONTRAST: "Editorial Contrast",
}

# Strategies that satisfy a color-forward request when detected in the palette.
_STRATEGY_ALIASES: dict[str, frozenset[str]] = {
    COMPLEMENTARY: frozenset({COMPLEMENTARY, EDITORIAL_CONTRAST}),
    SPLIT_COMPLEMENTARY: frozenset({SPLIT_COMPLEMENTARY, COMPLEMENTARY, EDITORIAL_CONTRAST}),
    TRIADIC: frozenset({TRIADIC, TETRADIC, SPLIT_COMPLEMENTARY}),
    TETRADIC: frozenset({TETRADIC, TRIADIC, SPLIT_COMPLEMENTARY, EDITORIAL_CONTRAST}),
    ANALOGOUS: frozenset({ANALOGOUS, MONOCHROMATIC, JEWEL_TONES, EARTH_TONES}),
    JEWEL_TONES: frozenset({JEWEL_TONES, ANALOGOUS, COMPLEMENTARY, TRIADIC}),
    EDITORIAL_CONTRAST: frozenset({EDITORIAL_CONTRAST, COMPLEMENTARY, SPLIT_COMPLEMENTARY, TRIADIC}),
    NEUTRAL_ACCENT: frozenset({NEUTRAL_ACCENT, QUIET_LUXURY, MONOCHROMATIC}),
    QUIET_LUXURY: frozenset({QUIET_LUXURY, NEUTRAL_ACCENT, MONOCHROMATIC, EARTH_TONES}),
    EARTH_TONES: frozenset({EARTH_TONES, ANALOGOUS, MONOCHROMATIC}),
    SOFT_PASTELS: frozenset({SOFT_PASTELS, ANALOGOUS, MONOCHROMATIC}),
    MONOCHROMATIC: frozenset({MONOCHROMATIC, QUIET_LUXURY, NEUTRAL_ACCENT}),
}

_COLOR_FOCUS_PATTERNS: tuple[tuple[re.Pattern[str], str, float], ...] = (
    (
        re.compile(
            r"\b(red|blue|green|pink|burgundy|maroon|navy|orange|yellow|purple|coral|teal)\b"
            r".{0,24}\b(outfit|look|dress|ensemble)\b|\b(outfit|look|dress|ensemble)\b"
            r".{0,24}\b(red|blue|green|pink|burgundy|maroon|navy|orange|yellow|purple|coral|teal)\b",
            re.I,
        ),
        "named_color_request",
        0.9,
    ),
    (
        re.compile(
            r"\b(colorful|vibrant|bold colors?|statement outfit|eye[- ]catching|"
            r"interesting colors?|unexpected combinations?|creative outfit|"
            r"fashion[- ]forward|editorial look)\b",
            re.I,
        ),
        "color_focus_request",
        0.88,
    ),
    (
        re.compile(r"\b(make it pop|stand out|high contrast|dramatic colors?)\b", re.I),
        "high_contrast_request",
        0.82,
    ),
)

_OCCASION_STRATEGY_HINTS: dict[str, tuple[str, float]] = {
    "office": (NEUTRAL_ACCENT, 0.22),
    "work": (NEUTRAL_ACCENT, 0.22),
    "business": (NEUTRAL_ACCENT, 0.22),
    "vacation": (JEWEL_TONES, 0.62),
    "travel": (JEWEL_TONES, 0.58),
    "beach": (ANALOGOUS, 0.60),
    "party": (EDITORIAL_CONTRAST, 0.72),
    "cocktail": (COMPLEMENTARY, 0.68),
    "evening": (COMPLEMENTARY, 0.65),
    "fashion": (EDITORIAL_CONTRAST, 0.80),
    "wedding": (ANALOGOUS, 0.38),
    "formal": (QUIET_LUXURY, 0.30),
}


@dataclass(frozen=True)
class ResolvedColorStrategy:
    """Active color strategy for one outfit request."""

    strategy: str
    label: str
    reason: str
    emphasis: float


def strategy_label(strategy: str) -> str:
    """Return a human-readable label for a strategy id."""
    return _STRATEGY_LABELS.get(strategy, strategy.replace("_", " ").title())


class ColorStrategyResolver:
    """Determine the primary color strategy before outfit ranking."""

    def resolve(
        self,
        *,
        user_message: str | None,
        occasion: str | None = None,
        style: str | None = None,
        creativity_level: CreativityLevel | int | None = None,
        creative_request: CreativeRequestAnalysis | None = None,
    ) -> ResolvedColorStrategy:
        analysis = creative_request or CreativeRequestAnalysis()
        creativity = self._coerce_creativity(creativity_level)
        normalized_style = (style or "").lower().replace("-", "_").replace(" ", "_")
        normalized_occasion = (occasion or "").lower().replace("-", " ").strip()
        message = user_message or ""

        emphasis = 0.35
        reason_parts: list[str] = []
        color_focus = False

        for pattern, signal, focus_emphasis in _COLOR_FOCUS_PATTERNS:
            if pattern.search(message):
                color_focus = True
                emphasis = max(emphasis, focus_emphasis)
                reason_parts.append(f"User requested a {signal.replace('_', ' ')}.")

        if normalized_style in {"colorful", "bold", "editorial", "very_bold", "very_bolder", "statement"}:
            emphasis = max(emphasis, 0.78 if normalized_style == "colorful" else 0.72)
            reason_parts.append(f"Style preference '{normalized_style}' prioritizes color composition.")

        if creativity.value >= CreativityLevel.EDITORIAL.value:
            emphasis = max(emphasis, 0.80)
        elif creativity.value >= CreativityLevel.BOLD.value:
            emphasis = max(emphasis, 0.68)

        if analysis.preferred_color_mode == ColorCompositionMode.EDITORIAL_COLOR_BLOCKING:
            emphasis = max(emphasis, 0.76)
            reason_parts.append("Editorial color blocking was requested.")
        elif analysis.preferred_color_mode == ColorCompositionMode.AVANT_GARDE:
            emphasis = max(emphasis, 0.84)
            reason_parts.append("Avant-garde color composition was requested.")

        occasion_strategy, occasion_emphasis = self._occasion_defaults(normalized_occasion)
        if not color_focus:
            emphasis = max(emphasis, occasion_emphasis)
            if normalized_occasion:
                reason_parts.append(f"Occasion '{normalized_occasion}' shapes the palette direction.")

        strategy = self._choose_strategy(
            color_focus=color_focus,
            normalized_style=normalized_style,
            creativity=creativity,
            analysis=analysis,
            occasion_strategy=occasion_strategy,
            message=message,
        )

        if normalized_style in {"minimal", "minimalist", "quiet_luxury", "classic", "old_money"}:
            strategy = QUIET_LUXURY if normalized_style != "classic" else NEUTRAL_ACCENT
            emphasis = min(emphasis, 0.24)
            reason_parts.append("Classic or quiet styling keeps color harmony secondary.")

        if creativity.value <= CreativityLevel.CONSERVATIVE.value and not color_focus:
            emphasis = min(emphasis, 0.28)

        if not reason_parts:
            reason_parts.append("Balanced color harmony supports the overall look.")

        return ResolvedColorStrategy(
            strategy=strategy,
            label=strategy_label(strategy),
            reason=" ".join(reason_parts[:2]),
            emphasis=round(min(1.0, max(0.1, emphasis)), 2),
        )

    @staticmethod
    def _coerce_creativity(level: CreativityLevel | int | None) -> CreativityLevel:
        if isinstance(level, CreativityLevel):
            return level
        if isinstance(level, int):
            try:
                return CreativityLevel(level)
            except ValueError:
                return CreativityLevel.default()
        return CreativityLevel.default()

    @staticmethod
    def _occasion_defaults(occasion: str) -> tuple[str, float]:
        for token, values in _OCCASION_STRATEGY_HINTS.items():
            if token in occasion:
                return values
        return ANALOGOUS, 0.35

    @staticmethod
    def _choose_strategy(
        *,
        color_focus: bool,
        normalized_style: str,
        creativity: CreativityLevel,
        analysis: CreativeRequestAnalysis,
        occasion_strategy: str,
        message: str,
    ) -> str:
        lowered = message.lower()
        if color_focus:
            if any(token in lowered for token in ("editorial", "fashion-forward", "fashion forward")):
                return EDITORIAL_CONTRAST
            if any(token in lowered for token in ("unexpected", "creative", "avant")):
                return TRIADIC
            if any(token in lowered for token in ("bold", "statement", "eye-catching", "eye catching")):
                return SPLIT_COMPLEMENTARY
            if "vibrant" in lowered or "colorful" in lowered:
                return TRIADIC if creativity.value >= CreativityLevel.BOLD.value else ANALOGOUS
            return COMPLEMENTARY

        if analysis.preferred_color_mode == ColorCompositionMode.AVANT_GARDE:
            return TRIADIC
        if analysis.preferred_color_mode == ColorCompositionMode.EDITORIAL_COLOR_BLOCKING:
            return EDITORIAL_CONTRAST
        if normalized_style == "colorful":
            return TRIADIC
        if normalized_style in {"bold", "statement", "very_bold", "very_bolder", "editorial"}:
            return SPLIT_COMPLEMENTARY
        if normalized_style in {"romantic", "soft"}:
            return SOFT_PASTELS
        if normalized_style in {"boho", "earthy"}:
            return EARTH_TONES
        if creativity.value >= CreativityLevel.BOLD.value:
            return COMPLEMENTARY
        return occasion_strategy


def evaluate_palette_alignment(
    colors: list[str | None],
    *,
    target_strategy: str,
    emphasis: float = 0.5,
) -> tuple[float, str | None, list[str]]:
    """Score how well a palette matches the requested color strategy."""
    normalized = normalize_colors(colors)
    if not normalized:
        return 0.0, None, []

    detected = classify_palette_harmony(normalized)
    principles: list[str] = []
    bonus = 0.0

    acceptable = _STRATEGY_ALIASES.get(target_strategy, frozenset({target_strategy}))
    if detected in acceptable:
        bonus += 3.5
        principles.append(f"{strategy_label(detected)} palette")
    elif detected is not None:
        bonus += 0.75
        principles.append(f"Partial color harmony ({strategy_label(detected)})")

    non_neutral = [color for color in normalized if not is_neutral(color)]
    if emphasis >= 0.55:
        if len(non_neutral) >= 2 and any(is_colorful_garment(color) for color in non_neutral):
            bonus += 1.5
            principles.append("Vivid color presence")
        elif len(non_neutral) == 0:
            bonus -= 2.75
            principles.append("Palette reads too neutral for a color-forward request")
        elif len(non_neutral) == 1 and emphasis >= 0.7:
            bonus -= 0.75

    if target_strategy in {JEWEL_TONES, EDITORIAL_CONTRAST, TRIADIC, COMPLEMENTARY}:
        if len(non_neutral) >= 2:
            bonus += 0.75
    if target_strategy in {QUIET_LUXURY, NEUTRAL_ACCENT, MONOCHROMATIC}:
        if len(non_neutral) <= 1:
            bonus += 1.0
        elif len(non_neutral) >= 3 and emphasis <= 0.35:
            bonus -= 0.5

    if target_strategy == SOFT_PASTELS and any(is_pastel(color) for color in normalized):
        bonus += 1.25

    scaled = round(bonus * (0.65 + emphasis * 0.85), 3)
    return scaled, detected, principles


def build_verified_color_explanation(
    *,
    target_strategy: str,
    detected_relationship: str | None,
    colors: list[str | None],
) -> str | None:
    """Return a grounded one-line color explanation for the selected outfit."""
    normalized = normalize_colors(colors)
    if not normalized or not detected_relationship:
        return None

    detected = classify_palette_harmony(normalized) or detected_relationship
    acceptable = _STRATEGY_ALIASES.get(target_strategy, frozenset({target_strategy}))
    if detected not in acceptable and detected_relationship not in acceptable:
        return None

    explanations = {
        COMPLEMENTARY: "I chose a complementary palette to create contrast while keeping the overall look balanced.",
        SPLIT_COMPLEMENTARY: "A split complementary palette adds energy without losing sophistication.",
        TRIADIC: "The triadic palette creates a vibrant, editorial balance across the look.",
        ANALOGOUS: "An analogous palette keeps the outfit harmonious and intentionally composed.",
        MONOCHROMATIC: "A monochromatic palette creates a refined, tonal silhouette.",
        NEUTRAL_ACCENT: "Neutrals anchor the look while a single accent adds focus.",
        QUIET_LUXURY: "A quiet luxury palette keeps the look timeless and understated.",
        JEWEL_TONES: "Jewel tones give the outfit depth and confident color presence.",
        EDITORIAL_CONTRAST: "High-contrast color blocking gives the outfit an editorial edge.",
        EARTH_TONES: "Earth tones keep the palette warm, grounded, and naturally cohesive.",
        SOFT_PASTELS: "Soft pastels create a gentle, romantic color story.",
        TETRADIC: "A tetradic palette delivers a bold, fashion-forward color composition.",
    }
    return explanations.get(detected) or explanations.get(detected_relationship)


def enrich_outfit_color_context(
    *,
    colors: list[str | None],
    target_strategy: str,
    emphasis: float,
    creativity_level: CreativityLevel | int | None = None,
) -> tuple[str | None, str | None, list[str]]:
    """Evaluate selected-outfit colors for brief enrichment and caption grounding."""
    normalized = normalize_colors(colors)
    if not normalized:
        return None, None, []

    creativity = ColorStrategyResolver._coerce_creativity(creativity_level)
    harmony_evaluator = ColorHarmonyEvaluator()
    score, relationship = harmony_evaluator.evaluate(
        normalized,
        creativity_level=creativity,
        color_mode=_strategy_to_color_mode(target_strategy),
    )
    detected = classify_palette_harmony(normalized) or relationship
    explanation = build_verified_color_explanation(
        target_strategy=target_strategy,
        detected_relationship=detected,
        colors=normalized,
    )
    goals: list[str] = []
    if explanation:
        goals.append(explanation)
    elif score.reasons:
        goals.append(score.reasons[0])
    return detected, explanation, goals


def _strategy_to_color_mode(strategy: str) -> str:
    if strategy in {EDITORIAL_CONTRAST, TRIADIC, TETRADIC, SPLIT_COMPLEMENTARY}:
        return ColorCompositionMode.EDITORIAL_COLOR_BLOCKING
    if strategy in {QUIET_LUXURY, NEUTRAL_ACCENT, MONOCHROMATIC}:
        return ColorCompositionMode.CLASSIC_HARMONY
    return ColorCompositionMode.ELEGANT_CONTRAST
