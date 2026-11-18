"""FashionReasoningProvider: compose outfits from Assorti-supplied candidates only."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from pydantic import BaseModel, Field

from app.ai.styling.styling_context import StylingContext

FASHION_PROMPT_VERSION = "v2-candidate-pick"


class FashionCandidateItem(BaseModel):
    """Sanitized garment attributes. No email, names, or auth data."""

    id: UUID
    category: str = ""
    subtype: str = ""
    layer_role: str = ""
    color: str = ""
    secondary_colors: list[str] = Field(default_factory=list)
    material: str = ""
    fit: str = ""
    pattern: str = ""
    pattern_scale: str = ""
    length: str = ""
    texture: str = ""
    silhouette: str = ""
    formality: str = ""
    season: str = ""
    heel_category: str = ""
    engine_bucket: str = ""


class FashionHardConstraints(BaseModel):
    no_heels: bool = False
    must_include_item_ids: list[UUID] = Field(default_factory=list)
    must_exclude_item_ids: list[UUID] = Field(default_factory=list)
    locked_item_ids: list[UUID] = Field(default_factory=list)
    rejected_signatures: list[list[UUID]] = Field(default_factory=list)
    require_footwear: bool = False


class FashionPersonalContext(BaseModel):
    """Learned preferences only. Never identity or credentials."""

    preferred_colors: list[str] = Field(default_factory=list)
    disliked_colors: list[str] = Field(default_factory=list)
    preferred_styles: list[str] = Field(default_factory=list)
    disliked_attributes: list[str] = Field(default_factory=list)
    evidence_notes: list[str] = Field(default_factory=list)


class FashionPlanRequest(BaseModel):
    """Input to the Fashion Brain. Candidate IDs are the only legal wardrobe."""

    styling_context: StylingContext = Field(default_factory=StylingContext)
    hard_constraints: FashionHardConstraints = Field(default_factory=FashionHardConstraints)
    personal_context: FashionPersonalContext = Field(default_factory=FashionPersonalContext)
    candidate_items: list[FashionCandidateItem] = Field(default_factory=list)
    candidate_outfit_ids: list[list[UUID]] = Field(default_factory=list)
    user_intent: str = ""
    response_language: str = "he"
    validation_feedback: list[str] = Field(default_factory=list)


class FashionPlan(BaseModel):
    """Structured fashion output. No hidden chain-of-thought."""

    selected_item_ids: list[UUID] = Field(default_factory=list)
    reasoning_tags: list[str] = Field(default_factory=list)
    style_direction: str | None = None
    explanation: str = ""
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    provider: str = ""
    model: str = ""
    prompt_version: str = FASHION_PROMPT_VERSION
    used_fallback: bool = False


class FashionReasoningProvider(Protocol):
    """Propose an outfit from candidate items only."""

    name: str

    def compose(self, request: FashionPlanRequest) -> FashionPlan:
        ...
