"""Schemas for Adèle fashion reasoning."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple
from app.ai.fashion_intelligence.schemas import FashionEvaluationReport


class OutfitCandidateBrief(BaseModel):
    """Sanitized outfit candidate for AI evaluation."""

    candidate_index: int = Field(ge=0)
    item_ids: list[UUID] = Field(min_length=1)
    engine_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Normalized outfit engine rank score in [0, 1].",
    )
    items: list[dict[str, str]] = Field(default_factory=list)
    rationale_tags: list[str] = Field(default_factory=list)


class CandidateDiversityBrief(BaseModel):
    """Diversity signals for one outfit candidate."""

    candidate_index: int = Field(ge=0)
    diversity_penalty: float = Field(default=0.0, ge=0.0)
    diversity_bonus: float = Field(default=0.0, ge=0.0)


class FashionReasoningRequest(BaseModel):
    """Input for the fashion reasoning agent."""

    user_message: str
    occasion: str | None = None
    season: str | None = None
    style: str | None = None
    creativity_level: int | None = None
    candidates: list[OutfitCandidateBrief] = Field(min_length=1, max_length=12)
    evaluation_reports: list[FashionEvaluationReport] = Field(default_factory=list)
    color_strategy: str | None = None
    color_strategy_reason: str | None = None
    color_emphasis: float = Field(default=0.35, ge=0.0, le=1.0)
    diversity_briefs: list[CandidateDiversityBrief] = Field(default_factory=list)
    repeat_requested: bool = False
    surprise_mode: bool = False
    required_item_ids: list[UUID] = Field(default_factory=list)


class FashionReasoningResult(BaseModel):
    """Structured output from the fashion reasoning agent."""

    winning_item_ids: tuple[UUID, ...]
    confidence: float = Field(ge=0.0, le=1.0)
    applied_principles: list[AppliedFashionPrinciple] = Field(default_factory=list)
    short_explanation: str = Field(min_length=1)
    rejected_candidate_indexes: list[int] = Field(default_factory=list)
    selected_candidate_index: int = Field(ge=0)
    intelligence_overall_score: float | None = Field(default=None, ge=0.0, le=10.0)
