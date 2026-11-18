"""Resolve color composition mode from creativity and request signals."""

from __future__ import annotations

from app.ai.intelligence.creative_request import CreativeRequestAnalysis
from app.ai.intelligence.japanese_color import JapaneseColorEvaluator
from app.ai.intelligence.schemas import ColorCompositionMode, CreativityLevel, color_mode_label


class ColorCompositionResolver:
    """Select the active color composition mode for a styling request."""

    def __init__(self) -> None:
        self._japanese_evaluator = JapaneseColorEvaluator()

    def resolve(
        self,
        *,
        creativity_level: CreativityLevel,
        creative_request: CreativeRequestAnalysis,
        colors: list[str],
        season: str | None = None,
        theatrical_requested: bool = False,
    ) -> tuple[str, str]:
        if creative_request.preferred_color_mode == ColorCompositionMode.AVANT_GARDE:
            if creativity_level.value >= CreativityLevel.EDITORIAL.value or theatrical_requested:
                return (
                    ColorCompositionMode.AVANT_GARDE,
                    color_mode_label(ColorCompositionMode.AVANT_GARDE),
                )

        if creative_request.preferred_color_mode == ColorCompositionMode.JAPANESE_HARMONY:
            return (
                ColorCompositionMode.JAPANESE_HARMONY,
                color_mode_label(ColorCompositionMode.JAPANESE_HARMONY),
            )

        if creative_request.preferred_color_mode == ColorCompositionMode.EDITORIAL_COLOR_BLOCKING:
            if creativity_level.value >= CreativityLevel.BOLD.value:
                return (
                    ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
                    color_mode_label(ColorCompositionMode.EDITORIAL_COLOR_BLOCKING),
                )

        if (
            creative_request.preferred_color_mode == ColorCompositionMode.CLASSIC_HARMONY
            or creativity_level == CreativityLevel.CONSERVATIVE
        ):
            return (
                ColorCompositionMode.CLASSIC_HARMONY,
                color_mode_label(ColorCompositionMode.CLASSIC_HARMONY),
            )

        if self._japanese_evaluator.matches_japanese_harmony(colors, season=season):
            if creativity_level.value >= CreativityLevel.ELEGANT.value:
                if "japanese_color_request" not in creative_request.signals:
                    return self._mode_for_creativity(creativity_level)
                return (
                    ColorCompositionMode.JAPANESE_HARMONY,
                    color_mode_label(ColorCompositionMode.JAPANESE_HARMONY),
                )

        if creativity_level == CreativityLevel.EDITORIAL:
            return (
                ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
                color_mode_label(ColorCompositionMode.EDITORIAL_COLOR_BLOCKING),
            )

        if creativity_level == CreativityLevel.BOLD:
            return (
                ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
                color_mode_label(ColorCompositionMode.EDITORIAL_COLOR_BLOCKING),
            )

        if creativity_level in {CreativityLevel.ELEGANT, CreativityLevel.TRENDY}:
            return (
                ColorCompositionMode.ELEGANT_CONTRAST,
                color_mode_label(ColorCompositionMode.ELEGANT_CONTRAST),
            )

        return (
            ColorCompositionMode.CLASSIC_HARMONY,
            color_mode_label(ColorCompositionMode.CLASSIC_HARMONY),
        )

    @staticmethod
    def _mode_for_creativity(creativity_level: CreativityLevel) -> tuple[str, str]:
        if creativity_level.value >= CreativityLevel.BOLD.value:
            mode = ColorCompositionMode.EDITORIAL_COLOR_BLOCKING
        elif creativity_level.value >= CreativityLevel.ELEGANT.value:
            mode = ColorCompositionMode.ELEGANT_CONTRAST
        else:
            mode = ColorCompositionMode.CLASSIC_HARMONY
        return mode, color_mode_label(mode)
