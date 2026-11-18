"""Structured outfit explanation schemas for Adèle presentation."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

from app.ai.fashion_intelligence.schemas import DimensionScores


class DecisionTrace(BaseModel):
    """Lightweight diagnostics for outfit selection debugging."""

    winning_candidate_index: int = Field(ge=0)
    winning_quality_score: float | None = Field(default=None, ge=0.0)
    runner_up_candidate_index: int | None = Field(default=None, ge=0)
    runner_up_quality_score: float | None = Field(default=None, ge=0.0)
    applied_weight_profile: str = "default"
    knowledge_modules_used: list[str] = Field(default_factory=list)
    candidates_evaluated: int = Field(default=0, ge=0)
    intelligence_weight: float = Field(default=0.75, ge=0.0, le=1.0)
    engine_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    personalization_dimension_score: float | None = Field(default=None, ge=0.0, le=10.0)


class SelectedGarmentExplanation(BaseModel):
    """Why one garment in the winning outfit was chosen."""

    item_id: UUID
    item_name: str
    category: str
    bucket: str
    reasons: list[str] = Field(default_factory=list)
    applied_modules: list[str] = Field(default_factory=list)


class RejectedAlternative(BaseModel):
    """A non-winning candidate and why it ranked lower."""

    candidate_index: int = Field(ge=0)
    item_names: list[str] = Field(default_factory=list)
    reason: str
    quality_score: float | None = Field(default=None, ge=0.0)
    intelligence_score: float | None = Field(default=None, ge=0.0, le=10.0)


class OutfitExplanation(BaseModel):
    """Structured reasoning produced by the Fashion Intelligence Engine."""

    selected_garments: list[SelectedGarmentExplanation] = Field(default_factory=list)
    applied_fashion_principles: list[str] = Field(default_factory=list)
    dimension_scores: DimensionScores = Field(default_factory=DimensionScores)
    quality_score: float | None = Field(default=None, ge=0.0)
    intelligence_score: float | None = Field(default=None, ge=0.0, le=10.0)
    engine_score: float | None = Field(default=None, ge=0.0, le=1.0)
    weight_profile: str = "default"
    style_profile_name: str | None = None
    color_harmony_notes: list[str] = Field(default_factory=list)
    style_notes: list[str] = Field(default_factory=list)
    occasion_notes: list[str] = Field(default_factory=list)
    layering_notes: list[str] = Field(default_factory=list)
    texture_notes: list[str] = Field(default_factory=list)
    preference_notes: list[str] = Field(default_factory=list)
    wardrobe_notes: list[str] = Field(default_factory=list)
    goal_notes: list[str] = Field(default_factory=list)
    compromises: list[str] = Field(default_factory=list)
    rejected_alternatives: list[RejectedAlternative] = Field(default_factory=list)
    narrative_seeds: list[str] = Field(min_length=1)
    decision_trace: DecisionTrace | None = None

    def to_prompt_payload(self) -> dict[str, object]:
        """Serialize deterministically for LLM prompt injection."""
        return self.model_dump(mode="json")
