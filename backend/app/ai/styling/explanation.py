"""Grounded recommendation reasons. LLM may phrase these; it must not invent IDs."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class OutfitExplanation(BaseModel):
    """Structured reasons produced by evaluators before captioning."""

    winner_item_ids: list[UUID] = Field(default_factory=list)
    scores: dict[str, float] = Field(default_factory=dict)
    fashion_reasons: list[str] = Field(default_factory=list)
    occasion_reasons: list[str] = Field(default_factory=list)
    context_reasons: list[str] = Field(default_factory=list)
    personal_reasons: list[str] = Field(default_factory=list)
    trend_reasons: list[str] = Field(default_factory=list)

    def scannable(self, *, limit: int = 3) -> list[str]:
        ordered = [
            *self.fashion_reasons,
            *self.occasion_reasons,
            *self.context_reasons,
            *self.personal_reasons,
            *self.trend_reasons,
        ]
        return [line.strip() for line in ordered if line.strip()][:limit]
