"""Schemas for hybrid fashion intelligence evaluation."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field

from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, FashionKnowledgeBundle
from app.ai.preference_learning.schemas import UserPreferenceProfile
from app.ai.wardrobe_intelligence.schemas import GoalProfile, WardrobeAnalysis


class ModuleEvaluationResult(BaseModel):
    """Score produced by a single fashion evaluator module."""

    module_id: str
    name: str
    score: float = Field(ge=0.0, le=10.0)
    confidence: float = Field(ge=0.0, le=1.0)
    applied_principles: list[AppliedFashionPrinciple] = Field(default_factory=list)
    explanation: str = ""


class DimensionScores(BaseModel):
    """Normalized dimension scores used by the weight engine."""

    color_harmony: float = Field(default=0.0, ge=0.0, le=10.0)
    style: float = Field(default=0.0, ge=0.0, le=10.0)
    texture: float = Field(default=0.0, ge=0.0, le=10.0)
    composition: float = Field(default=0.0, ge=0.0, le=10.0)
    occasion: float = Field(default=0.0, ge=0.0, le=10.0)
    season: float = Field(default=0.0, ge=0.0, le=10.0)
    versatility: float = Field(default=0.0, ge=0.0, le=10.0)
    balance: float = Field(default=0.0, ge=0.0, le=10.0)
    personalization: float = Field(default=0.0, ge=0.0, le=10.0)


class FashionEvaluationReport(BaseModel):
    """Complete deterministic evaluation for one outfit candidate."""

    candidate_index: int = Field(ge=0)
    item_ids: list[UUID] = Field(min_length=1)
    engine_score: float = Field(ge=0.0, le=1.0, default=0.0)
    dimension_scores: DimensionScores = Field(default_factory=DimensionScores)
    overall_score: float = Field(ge=0.0, le=10.0)
    module_results: list[ModuleEvaluationResult] = Field(default_factory=list)
    applied_principles: list[AppliedFashionPrinciple] = Field(default_factory=list)
    weight_profile: str = "default"


class CandidateEvaluationContext(BaseModel):
    """Context shared across evaluator modules for one reasoning request."""

    user_message: str = ""
    occasion: str | None = None
    season: str | None = None
    style: str | None = None
    creativity_level: int | None = None
    favorite_colors: list[str] = Field(default_factory=list)
    avoided_colors: list[str] = Field(default_factory=list)
    favorite_styles: list[str] = Field(default_factory=list)
    avoided_styles: list[str] = Field(default_factory=list)
    color_strategy: str | None = None
    color_strategy_reason: str | None = None
    color_emphasis: float = Field(default=0.35, ge=0.0, le=1.0)
    japanese_color_mode: bool = False
    fashion_knowledge: FashionKnowledgeBundle | None = None
    user_preference_profile: UserPreferenceProfile | None = None
    wardrobe_analysis: WardrobeAnalysis | None = None
    goal_profile: GoalProfile | None = None
    calendar_occasion: str | None = None
    calendar_dress_code: str | None = None
    scheduled_events_prompt: str | None = None
    styling_target_date: date | None = None
