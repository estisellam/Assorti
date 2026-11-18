"""Styling request context. All fields optional; hard filters must win over ranking."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class StylingContext(BaseModel):
    """Normalized request for Adèle outfit generation."""

    occasion: str | None = None
    dress_code: str | None = None
    season: str | None = None
    weather: str | None = None
    temperature: float | None = None
    indoor_outdoor: Literal["indoor", "outdoor", "mixed"] | None = None
    time_of_day: str | None = None
    activity: str | None = None
    comfort: str | None = None
    desired_formality: int | None = Field(default=None, ge=1, le=10)
    desired_style: str | None = None
    trendiness: str | None = None
    modesty: str | None = None
    include_colors: list[str] = Field(default_factory=list)
    exclude_colors: list[str] = Field(default_factory=list)
    must_include_item_ids: list[UUID] = Field(default_factory=list)
    must_exclude_item_ids: list[UUID] = Field(default_factory=list)
    no_heels: bool = False
    garment_requests: list[str] = Field(default_factory=list)
    locale: str | None = None
    desired_boldness: int | None = Field(default=None, ge=1, le=5)
    source: str | None = None
    free_text_occasion: str | None = None

    def hard_constraint_summary(self) -> dict[str, object]:
        """Facts that ranking and trends must never override."""
        return {
            "no_heels": self.no_heels,
            "must_include_item_ids": [str(item_id) for item_id in self.must_include_item_ids],
            "must_exclude_item_ids": [str(item_id) for item_id in self.must_exclude_item_ids],
            "exclude_colors": list(self.exclude_colors),
            "modesty": self.modesty,
        }
