"""Read-only dashboard analytics response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.ai.wardrobe_intelligence.schemas import WardrobeAnalysis, WardrobeInsight


class AnalyticsCount(BaseModel):
    """Label/count pair for chart rendering."""

    label: str
    value: int = Field(ge=0)


class CompletenessRow(BaseModel):
    """Wardrobe completeness score for one category group."""

    label: str
    percentage: int = Field(ge=0, le=100)


class OutfitAnalyticsSummary(BaseModel):
    """Aggregate outfit statistics for dashboard charts."""

    saved: int = Field(ge=0)
    favorite: int = Field(ge=0)
    generated: int = Field(ge=0)


class WardrobeDashboardAnalyticsResponse(BaseModel):
    """Dashboard analytics derived from wardrobe intelligence and repositories."""

    total_items: int = Field(ge=0)
    intelligence: WardrobeAnalysis
    wardrobe_distribution: list[AnalyticsCount] = Field(default_factory=list)
    season_distribution: list[AnalyticsCount] = Field(default_factory=list)
    color_distribution: list[AnalyticsCount] = Field(default_factory=list)
    completeness: list[CompletenessRow] = Field(default_factory=list)
    insight_cards: list[WardrobeInsight] = Field(default_factory=list)
    outfit_summary: OutfitAnalyticsSummary
    category_usage: list[AnalyticsCount] = Field(default_factory=list)
