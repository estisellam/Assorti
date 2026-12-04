"""Structured models for deterministic fashion intelligence."""

from __future__ import annotations

from enum import IntEnum
from uuid import UUID

from pydantic import BaseModel, Field


class CreativityLevel(IntEnum):
    """Structured creativity scale for styling decisions."""

    CONSERVATIVE = 1
    ELEGANT = 2
    TRENDY = 3
    BOLD = 4
    EDITORIAL = 5

    @property
    def label(self) -> str:
        return _CREATIVITY_LABELS[self]

    @property
    def styling_category(self) -> str:
        return _STYLING_CATEGORIES[self]

    @classmethod
    def default(cls) -> CreativityLevel:
        return cls.ELEGANT

    @classmethod
    def from_value(cls, value: int) -> CreativityLevel:
        try:
            return cls(value)
        except ValueError:
            return cls.default()


_CREATIVITY_LABELS: dict[CreativityLevel, str] = {
    CreativityLevel.CONSERVATIVE: "Conservative",
    CreativityLevel.ELEGANT: "Elegant",
    CreativityLevel.TRENDY: "Trendy",
    CreativityLevel.BOLD: "Bold",
    CreativityLevel.EDITORIAL: "Editorial",
}

_STYLING_CATEGORIES: dict[CreativityLevel, str] = {
    CreativityLevel.CONSERVATIVE: "Classic",
    CreativityLevel.ELEGANT: "Elegant",
    CreativityLevel.TRENDY: "Elegant",
    CreativityLevel.BOLD: "Bold",
    CreativityLevel.EDITORIAL: "Editorial",
}


class ColorCompositionMode:
    """Supported color composition modes for styling decisions."""

    CLASSIC_HARMONY = "classic_harmony"
    ELEGANT_CONTRAST = "elegant_contrast"
    JAPANESE_HARMONY = "japanese_harmony"
    EDITORIAL_COLOR_BLOCKING = "editorial_color_blocking"
    AVANT_GARDE = "avant_garde"


_COLOR_MODE_LABELS: dict[str, str] = {
    ColorCompositionMode.CLASSIC_HARMONY: "Classic Harmony",
    ColorCompositionMode.ELEGANT_CONTRAST: "Elegant Contrast",
    ColorCompositionMode.JAPANESE_HARMONY: "Japanese Harmony",
    ColorCompositionMode.EDITORIAL_COLOR_BLOCKING: "Editorial Color Blocking",
    ColorCompositionMode.AVANT_GARDE: "Avant-Garde",
}


def color_mode_label(mode: str) -> str:
    """Return the human-readable label for a color composition mode."""
    return _COLOR_MODE_LABELS.get(mode, mode.replace("_", " ").title())


class ScoreDimension(BaseModel):
    """Single scored fashion dimension with explainability metadata."""

    score: float = Field(ge=0.0, le=10.0)
    confidence: float = Field(ge=0.0, le=1.0)
    reasons: list[str] = Field(default_factory=list)
    applied_rules: list[str] = Field(default_factory=list)
    missing_data: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class FashionScore(BaseModel):
    """Backend-owned multidimensional fashion scoring."""

    color_harmony: ScoreDimension
    silhouette_balance: ScoreDimension
    texture_coordination: ScoreDimension
    style_profile_fit: ScoreDimension
    creativity: ScoreDimension
    color_creativity: ScoreDimension | None = None
    editorial_impact: ScoreDimension | None = None
    occasion_fit: ScoreDimension | None = None
    trend_relevance: ScoreDimension | None = None
    elegance: ScoreDimension | None = None
    originality: ScoreDimension | None = None
    accessory_coherence: ScoreDimension | None = None


class AnalyzedItem(BaseModel):
    """Verified wardrobe item included in stylist analysis."""

    id: UUID
    name: str
    category: str
    color: str | None = None
    season: str | None = None
    occasion: str | None = None
    tags: list[str] = Field(default_factory=list)
    inferred_textures: list[str] = Field(default_factory=list)
    inferred_silhouette: str | None = None
    is_statement_candidate: bool = False


class StylistBrief(BaseModel):
    """Verified backend facts passed to the LLM for editorial explanation."""

    creativity_level: int = Field(ge=1, le=5)
    creativity_label: str
    styling_category: str = "Elegant"
    color_composition_mode: str = ColorCompositionMode.CLASSIC_HARMONY
    color_composition_label: str = "Classic Harmony"
    creative_request_signals: list[str] = Field(default_factory=list)
    editorial_guidance: list[str] = Field(default_factory=list)
    response_style: list[str] = Field(default_factory=list)
    requested_colors: list[str] = Field(default_factory=list)
    requested_style: str | None = None
    requested_occasion: str | None = None
    requested_season: str | None = None
    style_profile_id: str | None = None
    style_profile_name: str | None = None
    analyzed_items: list[AnalyzedItem] = Field(default_factory=list)
    dominant_colors: list[str] = Field(default_factory=list)
    color_relationship: str | None = None
    color_strategy: str | None = None
    color_strategy_label: str | None = None
    color_strategy_reason: str | None = None
    color_emphasis: float = Field(default=0.35, ge=0.0, le=1.0)
    color_explanation: str | None = None
    silhouette_contrast: str | None = None
    texture_relationship: str | None = None
    statement_pieces: list[str] = Field(default_factory=list)
    fashion_scores: FashionScore
    warnings: list[str] = Field(default_factory=list)
    explanation_goals: list[str] = Field(default_factory=list)
    missing_data: list[str] = Field(default_factory=list)
    generated_outfit_item_ids: list[UUID] = Field(default_factory=list)
    selected_outfit_items: list[dict[str, str]] = Field(default_factory=list)
    outfit_engine_score: float | None = None
    applied_fashion_principles: list[str] = Field(default_factory=list)
    fashion_reasoning_explanation: str | None = None
    fashion_reasoning_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    outfit_explanation: dict[str, object] | None = None
    taste: dict[str, list[str] | str] | None = None

    def to_prompt_payload(self) -> dict[str, object]:
        """Serialize the brief deterministically for prompt injection."""
        return self.model_dump(mode="json")

    def to_caption_prompt_payload(self) -> dict[str, object]:
        """Minimal locked-outfit facts for LLM caption writing."""
        payload: dict[str, object] = {
            "generated_outfit_item_ids": [
                str(item_id) for item_id in self.generated_outfit_item_ids
            ],
            "selected_outfit_items": self.selected_outfit_items,
            "requested_occasion": self.requested_occasion,
            "requested_style": self.requested_style,
            "requested_season": self.requested_season,
            "requested_colors": self.requested_colors,
            "style_profile_name": self.style_profile_name,
            "color_strategy": self.color_strategy_label or self.color_strategy,
            "color_explanation": self.color_explanation,
            "applied_fashion_principles": self.applied_fashion_principles,
            "fashion_reasoning_explanation": self.fashion_reasoning_explanation,
            "outfit_explanation": _caption_outfit_explanation(self.outfit_explanation),
            "taste": self.taste,
        }
        return {
            key: value
            for key, value in payload.items()
            if value not in (None, [], {})
        }


_CAPTION_EXPLANATION_KEYS: tuple[str, ...] = (
    "narrative_seeds",
    "wardrobe_notes",
    "goal_notes",
    "color_harmony_notes",
    "style_notes",
    "occasion_notes",
    "texture_notes",
    "layering_notes",
    "preference_notes",
    "compromises",
)


def _caption_outfit_explanation(
    outfit_explanation: dict[str, object] | None,
) -> dict[str, object] | None:
    """Keep only caption-grounding fields from a full outfit explanation."""
    if not outfit_explanation:
        return None
    slim: dict[str, object] = {}
    for key in _CAPTION_EXPLANATION_KEYS:
        value = outfit_explanation.get(key)
        if value in (None, [], ""):
            continue
        slim[key] = value
    return slim or None
