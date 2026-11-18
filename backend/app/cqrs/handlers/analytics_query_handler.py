"""Dashboard analytics query handler."""

from __future__ import annotations

from app.ai.wardrobe_index.provider import CachedOutfitWardrobeProvider
from app.ai.wardrobe_intelligence.service import WardrobeIntelligenceService
from app.cqrs.queries.analytics import GetDashboardAnalyticsQuery
from app.queries.wardrobe_dashboard_analytics import (
    category_usage_from_outfits,
    completeness_rows,
    season_distribution,
    wardrobe_distribution,
)
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.outfit_repository import OutfitFilters, OutfitRepository
from app.schemas.outfit import OutfitSort
from app.schemas.wardrobe_analytics import (
    AnalyticsCount,
    OutfitAnalyticsSummary,
    WardrobeDashboardAnalyticsResponse,
)


class GetDashboardAnalyticsQueryHandler:
    """Build dashboard analytics using existing read-side helpers."""

    def __init__(
        self,
        wardrobe_provider: CachedOutfitWardrobeProvider,
        clothing_item_repository: ClothingItemRepository,
        outfit_repository: OutfitRepository,
    ) -> None:
        self._wardrobe_provider = wardrobe_provider
        self._clothing_item_repository = clothing_item_repository
        self._outfit_repository = outfit_repository

    def handle(
        self,
        query: GetDashboardAnalyticsQuery,
    ) -> WardrobeDashboardAnalyticsResponse:
        """Return wardrobe analytics for the dashboard."""
        index = self._wardrobe_provider.get_index(query.user_id)
        analysis = WardrobeIntelligenceService().analyze(index)
        bucket_counts = index.bucket_counts()

        outfits = self._outfit_repository.list_by_user(
            query.user_id,
            OutfitFilters(),
            OutfitSort.NEWEST,
        )
        outfit_summary = OutfitAnalyticsSummary(
            saved=len(outfits),
            favorite=sum(1 for outfit in outfits if outfit.is_favorite),
            generated=sum(1 for outfit in outfits if outfit.generated_by),
        )

        color_distribution = [
            AnalyticsCount(label=record.color.title(), value=record.count)
            for record in self._clothing_item_repository.get_color_counts_by_user(
                query.user_id
            )[:10]
        ]

        return WardrobeDashboardAnalyticsResponse(
            total_items=analysis.total_items,
            intelligence=analysis,
            wardrobe_distribution=wardrobe_distribution(bucket_counts),
            season_distribution=season_distribution(
                self._clothing_item_repository.get_season_counts_by_user(query.user_id)
            ),
            color_distribution=color_distribution,
            completeness=completeness_rows(bucket_counts),
            insight_cards=list(analysis.insights[:4]),
            outfit_summary=outfit_summary,
            category_usage=category_usage_from_outfits(outfits),
        )
