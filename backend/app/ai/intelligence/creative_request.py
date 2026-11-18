"""Detect creative styling intent from natural-language requests."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.intelligence.schemas import ColorCompositionMode, CreativityLevel


@dataclass(frozen=True)
class CreativeRequestAnalysis:
    """Outcome of parsing a user message for creative styling signals."""

    creativity_boost: int = 0
    minimum_creativity: int | None = None
    preferred_color_mode: str | None = None
    signals: tuple[str, ...] = ()
    theatrical_requested: bool = False


_CREATIVE_PATTERNS: tuple[tuple[re.Pattern[str], CreativeRequestAnalysis], ...] = (
    (
        re.compile(r"\bsurprise me\b", re.I),
        CreativeRequestAnalysis(creativity_boost=2, signals=("surprise_me",), minimum_creativity=4),
    ),
    (
        re.compile(r"\b(something different|be creative|show me something new)\b", re.I),
        CreativeRequestAnalysis(creativity_boost=2, signals=("creative_exploration",), minimum_creativity=4),
    ),
    (
        re.compile(r"\b(something bold|make me stand out|stand out)\b", re.I),
        CreativeRequestAnalysis(creativity_boost=2, signals=("bold_request",)),
    ),
    (
        re.compile(r"\b(editorial outfit|editorial look|fashion week|vogue style)\b", re.I),
        CreativeRequestAnalysis(
            minimum_creativity=CreativityLevel.EDITORIAL.value,
            preferred_color_mode=ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
            signals=("editorial_request",),
        ),
    ),
    (
        re.compile(r"\b(vogue|runway|fashion week look)\b", re.I),
        CreativeRequestAnalysis(
            creativity_boost=2,
            preferred_color_mode=ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
            signals=("fashion_week_request",),
        ),
    ),
    (
        re.compile(
            r"\b(nobody would normally wear|unexpected|avant[- ]garde|theatrical)\b",
            re.I,
        ),
        CreativeRequestAnalysis(
            minimum_creativity=CreativityLevel.EDITORIAL.value,
            preferred_color_mode=ColorCompositionMode.AVANT_GARDE,
            signals=("avant_garde_request",),
        ),
    ),
    (
        re.compile(r"\btheatrical\b", re.I),
        CreativeRequestAnalysis(
            minimum_creativity=CreativityLevel.EDITORIAL.value,
            preferred_color_mode=ColorCompositionMode.AVANT_GARDE,
            signals=("theatrical_request",),
            theatrical_requested=True,
        ),
    ),
    (
        re.compile(r"\bjapanese[- ]inspired\b|\bjapanese color\b|\bkasane\b", re.I),
        CreativeRequestAnalysis(
            creativity_boost=1,
            preferred_color_mode=ColorCompositionMode.JAPANESE_HARMONY,
            signals=("japanese_color_request",),
        ),
    ),
    (
        re.compile(
            r"\b(colorful outfit|vibrant outfit|statement outfit|eye[- ]catching|"
            r"bold colors?|interesting colors?|unexpected combinations?|"
            r"creative outfit|fashion[- ]forward|editorial look)\b",
            re.I,
        ),
        CreativeRequestAnalysis(
            creativity_boost=2,
            minimum_creativity=CreativityLevel.BOLD.value,
            preferred_color_mode=ColorCompositionMode.EDITORIAL_COLOR_BLOCKING,
            signals=("color_focus_request",),
        ),
    ),
    (
        re.compile(r"\bquiet luxury|timeless|classic look\b", re.I),
        CreativeRequestAnalysis(
            preferred_color_mode=ColorCompositionMode.CLASSIC_HARMONY,
            signals=("classic_request",),
        ),
    ),
)


class CreativeRequestDetector:
    """Parse user messages for creative styling cues."""

    def analyze(self, message: str | None) -> CreativeRequestAnalysis:
        if not message or not message.strip():
            return CreativeRequestAnalysis()

        boost = 0
        minimum: int | None = None
        preferred_mode: str | None = None
        signals: list[str] = []
        theatrical = False

        for pattern, result in _CREATIVE_PATTERNS:
            if not pattern.search(message):
                continue
            boost = max(boost, result.creativity_boost)
            if result.minimum_creativity is not None:
                minimum = max(minimum or 0, result.minimum_creativity)
            if result.preferred_color_mode is not None:
                preferred_mode = result.preferred_color_mode
            signals.extend(result.signals)
            theatrical = theatrical or result.theatrical_requested

        return CreativeRequestAnalysis(
            creativity_boost=boost,
            minimum_creativity=minimum,
            preferred_color_mode=preferred_mode,
            signals=tuple(dict.fromkeys(signals)),
            theatrical_requested=theatrical,
        )

    def resolve_creativity_level(
        self,
        *,
        explicit_level: int | None,
        message: str | None,
    ) -> tuple[CreativityLevel, CreativeRequestAnalysis]:
        analysis = self.analyze(message)
        if explicit_level is not None:
            try:
                base = CreativityLevel(explicit_level)
            except ValueError:
                base = CreativityLevel.default()
        else:
            base = CreativityLevel.default()

        boosted_value = min(
            CreativityLevel.EDITORIAL.value,
            base.value + analysis.creativity_boost,
        )
        if analysis.minimum_creativity is not None:
            boosted_value = max(boosted_value, analysis.minimum_creativity)

        return CreativityLevel.from_value(boosted_value), analysis
