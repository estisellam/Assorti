"""Deterministic preference learning schemas."""

from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


class PreferenceSignal(BaseModel):
    """One learned preference with confidence metadata."""

    value: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_count: int = Field(ge=1, default=1)
    last_updated: datetime = Field(default_factory=utc_now)

    @staticmethod
    def top_confidence_values(signals: list[PreferenceSignal], *, limit: int = 5) -> list[str]:
        """Return the highest-confidence signal values."""
        ranked = sorted(signals, key=lambda signal: signal.confidence, reverse=True)
        return [signal.value for signal in ranked[:limit]]


class UserPreferenceProfile(BaseModel):
    """Structured, confidence-based user preference profile."""

    favorite_colors: list[PreferenceSignal] = Field(default_factory=list)
    disliked_colors: list[PreferenceSignal] = Field(default_factory=list)
    favorite_shoe_categories: list[PreferenceSignal] = Field(default_factory=list)
    disliked_shoe_categories: list[PreferenceSignal] = Field(default_factory=list)
    favorite_accessories: list[PreferenceSignal] = Field(default_factory=list)
    favorite_silhouettes: list[PreferenceSignal] = Field(default_factory=list)
    favorite_fabrics: list[PreferenceSignal] = Field(default_factory=list)
    preferred_style_profiles: list[PreferenceSignal] = Field(default_factory=list)
    preferred_color_harmonies: list[PreferenceSignal] = Field(default_factory=list)
    preferred_creativity_level: PreferenceSignal | None = None
    preferred_outfit_boldness: PreferenceSignal | None = None
    preferred_layering_level: PreferenceSignal | None = None
    preferred_formality: PreferenceSignal | None = None
    frequently_selected_garment_ids: list[PreferenceSignal] = Field(default_factory=list)
    frequently_rejected_garment_ids: list[PreferenceSignal] = Field(default_factory=list)

    def has_signals(self) -> bool:
        """Return True when at least one learned preference is present."""
        scalar_fields = (
            self.preferred_creativity_level,
            self.preferred_outfit_boldness,
            self.preferred_layering_level,
            self.preferred_formality,
        )
        list_fields = (
            self.favorite_colors,
            self.disliked_colors,
            self.favorite_shoe_categories,
            self.disliked_shoe_categories,
            self.favorite_accessories,
            self.favorite_silhouettes,
            self.favorite_fabrics,
            self.preferred_style_profiles,
            self.preferred_color_harmonies,
            self.frequently_selected_garment_ids,
            self.frequently_rejected_garment_ids,
        )
        return any(field is not None for field in scalar_fields) or any(list_fields)

    def flatten_favorite_colors(self) -> list[str]:
        return PreferenceSignal.top_confidence_values(self.favorite_colors)

    def flatten_disliked_colors(self) -> list[str]:
        return PreferenceSignal.top_confidence_values(self.disliked_colors)

    def flatten_preferred_styles(self) -> list[str]:
        return PreferenceSignal.top_confidence_values(self.preferred_style_profiles)
