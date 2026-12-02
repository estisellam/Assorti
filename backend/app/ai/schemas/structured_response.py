"""Structured Adèle response schemas for AI message payloads."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.ai.intelligence.schemas import FashionScore
from app.ai.schemas.recommendation_constants import (
    EstimatedImpact,
    RecommendationPriority,
    WardrobeBalance,
    WardrobeGapType,
)


class FollowUpSuggestion(BaseModel):
    """Context-aware follow-up chip shown after an Adèle response."""

    label: str = Field(min_length=1)
    message: str = Field(min_length=1)


class ShoppingRecommendation(BaseModel):
    """A reasoned shopping suggestion derived from wardrobe analysis."""

    suggestion: str = Field(min_length=1)
    reasoning: str = Field(min_length=1)
    category: str | None = None
    priority: RecommendationPriority | None = None
    related_styles: list[str] = Field(default_factory=list)
    estimated_impact: EstimatedImpact | None = None
    generated_from: list[str] = Field(default_factory=list)
    action_label: str | None = None
    action_prompt: str | None = None


class RecommendationExplanation(BaseModel):
    """Explanation for a recommended wardrobe item or outfit."""

    item_id: UUID | None = None
    outfit_id: UUID | None = None
    explanation: str = ""
    colors_influenced: list[str] = Field(default_factory=list)
    style_profiles_used: list[str] = Field(default_factory=list)
    preferences_considered: list[str] = Field(default_factory=list)
    generated_from: list[str] = Field(default_factory=list)


class ItemRecommendationDetail(BaseModel):
    """Rich scoring and explainability for a recommended clothing item."""

    item_id: UUID
    recommendation_score: float = Field(default=0.5, ge=0.0, le=1.0)
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    recommendation_priority: RecommendationPriority = RecommendationPriority.MEDIUM
    match_factors: list[str] = Field(default_factory=list)
    explanation: str = ""
    generated_from: list[str] = Field(default_factory=list)
    influencing_item_ids: list[UUID] = Field(default_factory=list)
    style_profiles_used: list[str] = Field(default_factory=list)
    colors_considered: list[str] = Field(default_factory=list)
    preferences_considered: list[str] = Field(default_factory=list)


class OutfitRecommendationDetail(BaseModel):
    """Rich scoring and explainability for a recommended outfit."""

    outfit_id: UUID
    overall_score: float = Field(default=0.5, ge=0.0, le=1.0)
    style_score: float = Field(default=0.5, ge=0.0, le=1.0)
    color_score: float = Field(default=0.5, ge=0.0, le=1.0)
    season_score: float = Field(default=0.5, ge=0.0, le=1.0)
    occasion_score: float = Field(default=0.5, ge=0.0, le=1.0)
    explanation: str = ""
    generated_from: list[str] = Field(default_factory=list)
    style_profiles_used: list[str] = Field(default_factory=list)
    colors_considered: list[str] = Field(default_factory=list)
    preferences_considered: list[str] = Field(default_factory=list)
    influencing_item_ids: list[UUID] = Field(default_factory=list)


class GeneratedOutfitItemSnapshot(BaseModel):
    """Renderable wardrobe item attached to a generated look."""

    id: UUID
    name: str = ""
    category: str | None = None
    image_path: str | None = None
    image_crop: dict | None = None
    color: str | None = None


class GeneratedOutfitRecommendation(BaseModel):
    """Outfit assembled by the backend from owned wardrobe items."""

    item_ids: list[UUID] = Field(min_length=1)
    overall_score: float = Field(ge=0.0, le=1.0, default=0.75)
    name: str | None = None
    style_label: str | None = None
    occasion: str | None = None
    dominant_palette: str | None = None
    style_family: str | None = None
    stylist_notes: str | None = None
    applied_principles: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    reasoning_summary: str | None = None
    generated_from: list[str] = Field(default_factory=lambda: ["outfit_engine"])
    items: list[GeneratedOutfitItemSnapshot] = Field(default_factory=list)


class ConfidenceBreakdown(BaseModel):
    """Multi-dimensional confidence for recommendations."""

    overall_confidence: float = Field(ge=0.0, le=1.0)
    style_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    color_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    occasion_confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class RecommendationExplainability(BaseModel):
    """Aggregate explainability metadata for the response."""

    summary: str | None = None
    colors_influenced: list[str] = Field(default_factory=list)
    style_profiles_used: list[str] = Field(default_factory=list)
    influencing_item_ids: list[UUID] = Field(default_factory=list)
    preferences_considered: list[str] = Field(default_factory=list)
    generated_from: list[str] = Field(default_factory=list)


class WardrobeGapEntry(BaseModel):
    """Single structured wardrobe gap or imbalance."""

    gap_type: WardrobeGapType | str
    description: str = Field(min_length=1)
    severity: RecommendationPriority = RecommendationPriority.MEDIUM
    category: str | None = None
    color: str | None = None
    season: str | None = None
    title: str | None = None
    action_label: str | None = None
    action_prompt: str | None = None


class WardrobeGapAnalysis(BaseModel):
    """Structured wardrobe gap and balance analysis."""

    missing_categories: list[str] = Field(default_factory=list)
    color_imbalances: list[WardrobeGapEntry] = Field(default_factory=list)
    missing_seasonal_items: list[WardrobeGapEntry] = Field(default_factory=list)
    wardrobe_balance: WardrobeBalance | None = None
    duplicate_categories: list[str] = Field(default_factory=list)
    missing_formal_wear: bool = False
    missing_casual_wear: bool = False
    gaps: list[WardrobeGapEntry] = Field(default_factory=list)
    total_insight_count: int = 0
    insight_overflow_count: int = 0


class RecommendationMetadata(BaseModel):
    """Metadata describing recommendation generation quality."""

    generated_at: datetime
    model_name: str = Field(min_length=1)
    recommendation_version: str = Field(min_length=1)
    prompt_version: str = Field(min_length=1)
    context_version: str = Field(min_length=1)


class OutfitEngineDiagnosticsDetail(BaseModel):
    """Deterministic outfit engine audit data for developer mode."""

    database_item_count: int = 0
    engine_item_count: int = 0
    bucket_counts: dict[str, int] = Field(default_factory=dict)
    candidates_evaluated: int = 0
    candidates_accepted: int = 0
    candidate_rejections: dict[str, int] = Field(default_factory=dict)
    candidate_rejection_samples: list[dict[str, object]] = Field(default_factory=list)
    garment_rejections: list[dict[str, str]] = Field(default_factory=list)
    failure_reason: str | None = None
    fallback_used: bool = False
    compromise_reasons: list[str] = Field(default_factory=list)
    selected_candidate_ids: list[UUID] = Field(default_factory=list)
    selected_candidate_score: float | None = None
    color_strategy: str | None = None
    color_strategy_reason: str | None = None


class AdelleStructuredResponse(BaseModel):
    """Structured payload returned alongside Adèle's natural language answer."""

    recommended_item_ids: list[UUID] = Field(default_factory=list)
    recommended_outfit_ids: list[UUID] = Field(default_factory=list)
    missing_categories: list[str] = Field(default_factory=list)
    shopping_recommendations: list[ShoppingRecommendation] = Field(default_factory=list)
    explanations: list[RecommendationExplanation] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    item_recommendations: list[ItemRecommendationDetail] = Field(default_factory=list)
    outfit_recommendations: list[OutfitRecommendationDetail] = Field(default_factory=list)
    generated_outfit: GeneratedOutfitRecommendation | None = None
    confidence_breakdown: ConfidenceBreakdown | None = None
    explainability: RecommendationExplainability | None = None
    wardrobe_gaps: WardrobeGapAnalysis | None = None
    recommendation_metadata: RecommendationMetadata | None = None
    fashion_scores: FashionScore | None = None
    engine_diagnostics: OutfitEngineDiagnosticsDetail | None = None
    follow_up_suggestions: list[FollowUpSuggestion] = Field(default_factory=list)
    clarification_field: str | None = None
    active_intent: str | None = None
    identity_topic: str | None = None
    ui_locale: str | None = None
    detected_message_language: str | None = None
    conversation_language: str | None = None
    resolved_response_language: str | None = None
    composer_language: str | None = None
