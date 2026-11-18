"""Deterministic wardrobe gap analysis from scoped context."""

from __future__ import annotations

from app.ai.schemas.recommendation_constants import (
    RecommendationPriority,
    WardrobeBalance,
    WardrobeGapType,
)
from app.ai.schemas.structured_response import WardrobeGapAnalysis, WardrobeGapEntry
from app.ai.schemas.wardrobe_context import WardrobeContext

_FORMAL_OCCASIONS = frozenset({"formal", "business", "office", "work"})
_CASUAL_OCCASIONS = frozenset({"casual", "weekend", "everyday"})
_STANDARD_SEASONS = frozenset({"spring", "summer", "autumn", "winter"})


class WardrobeGapAnalyzer:
    """Build structured wardrobe gap analysis from wardrobe context."""

    def analyze(self, context: WardrobeContext) -> WardrobeGapAnalysis:
        """Return structured wardrobe gaps derived from statistics."""
        gaps: list[WardrobeGapEntry] = []
        missing_categories = list(context.underrepresented_categories)

        for category in missing_categories:
            entry = WardrobeGapEntry(
                gap_type=WardrobeGapType.MISSING_CATEGORY,
                category=category,
                description=(
                    f"Your wardrobe has depth elsewhere, but very few versatile {category.lower()} pieces."
                ),
                severity=RecommendationPriority.HIGH,
            )
            gaps.append(entry)

        color_imbalances = self._analyze_color_imbalance(context)
        gaps.extend(color_imbalances)

        missing_seasonal = self._analyze_seasonal_gaps(context)
        gaps.extend(missing_seasonal)

        duplicate_categories = self._find_duplicate_heavy_categories(context)
        for category in duplicate_categories:
            gaps.append(
                WardrobeGapEntry(
                    gap_type=WardrobeGapType.DUPLICATE_CATEGORY,
                    category=category,
                    description=f"The wardrobe contains a heavy concentration of {category} items.",
                    severity=RecommendationPriority.MEDIUM,
                )
            )

        missing_formal = not self._has_occasion_coverage(context, _FORMAL_OCCASIONS)
        missing_casual = not self._has_occasion_coverage(context, _CASUAL_OCCASIONS)
        if missing_formal:
            gaps.append(
                WardrobeGapEntry(
                    gap_type=WardrobeGapType.MISSING_FORMAL_WEAR,
                    description=(
                        "You have elegant pieces, but a structured blazer or tailored trousers "
                        "would dramatically increase formal versatility."
                    ),
                    severity=RecommendationPriority.HIGH,
                )
            )
        if missing_casual:
            gaps.append(
                WardrobeGapEntry(
                    gap_type=WardrobeGapType.MISSING_CASUAL_WEAR,
                    description="The wardrobe lacks casual everyday options.",
                    severity=RecommendationPriority.MEDIUM,
                )
            )

        balance = self._assess_balance(context)
        if balance == WardrobeBalance.SKEWED:
            gaps.append(
                WardrobeGapEntry(
                    gap_type=WardrobeGapType.WARDROBE_BALANCE,
                    description="The wardrobe is skewed toward a narrow set of categories or colors.",
                    severity=RecommendationPriority.MEDIUM,
                )
            )
        elif balance == WardrobeBalance.SPARSE:
            gaps.append(
                WardrobeGapEntry(
                    gap_type=WardrobeGapType.WARDROBE_BALANCE,
                    description="The wardrobe is sparse and may need foundational pieces.",
                    severity=RecommendationPriority.HIGH,
                )
            )

        return WardrobeGapAnalysis(
            missing_categories=missing_categories,
            color_imbalances=color_imbalances,
            missing_seasonal_items=missing_seasonal,
            wardrobe_balance=balance,
            duplicate_categories=duplicate_categories,
            missing_formal_wear=missing_formal,
            missing_casual_wear=missing_casual,
            gaps=gaps,
        )

    @staticmethod
    def _analyze_color_imbalance(context: WardrobeContext) -> list[WardrobeGapEntry]:
        if not context.color_distribution:
            return []
        total = sum(entry.count for entry in context.color_distribution)
        if total <= 0:
            return []
        average = total / len(context.color_distribution)
        threshold = max(average * 1.8, average + 2)
        imbalances: list[WardrobeGapEntry] = []
        for entry in context.color_distribution:
            if entry.count >= threshold:
                imbalances.append(
                    WardrobeGapEntry(
                        gap_type=WardrobeGapType.COLOR_IMBALANCE,
                        color=entry.color,
                        description=(
                            f"Most of your wardrobe revolves around {entry.color.lower()} tones — "
                            "a contrasting accent would unlock stronger combinations."
                        ),
                        severity=RecommendationPriority.MEDIUM,
                    )
                )
        return imbalances

    @staticmethod
    def _analyze_seasonal_gaps(context: WardrobeContext) -> list[WardrobeGapEntry]:
        present_seasons = {
            entry.season.strip().lower().replace("fall", "autumn")
            for entry in context.season_distribution
            if entry.season and entry.count > 0
        }
        missing: list[WardrobeGapEntry] = []
        for season in _STANDARD_SEASONS:
            if season not in present_seasons:
                missing.append(
                    WardrobeGapEntry(
                        gap_type=WardrobeGapType.MISSING_SEASONAL,
                        season=season,
                        description=f"The wardrobe lacks dedicated {season} items.",
                        severity=RecommendationPriority.MEDIUM,
                    )
                )
        return missing

    @staticmethod
    def _find_duplicate_heavy_categories(context: WardrobeContext) -> list[str]:
        if not context.category_breakdown:
            return []
        total = sum(entry.count for entry in context.category_breakdown)
        if total <= 0:
            return []
        average = total / len(context.category_breakdown)
        threshold = max(average * 2.0, average + 3)
        return [
            entry.category
            for entry in context.category_breakdown
            if entry.count >= threshold
        ]

    @staticmethod
    def _has_occasion_coverage(context: WardrobeContext, occasions: frozenset[str]) -> bool:
        for item in (*context.wardrobe_items, *context.favorite_items, *context.recently_added):
            if item.occasion and item.occasion.strip().lower() in occasions:
                return True
        for outfit in (*context.saved_outfits, *context.favorite_outfits):
            if outfit.occasion and outfit.occasion.strip().lower() in occasions:
                return True
        return False

    @staticmethod
    def _assess_balance(context: WardrobeContext) -> WardrobeBalance | None:
        total_items = context.wardrobe_summary.total_items
        if total_items == 0:
            return WardrobeBalance.SPARSE
        if total_items < 5:
            return WardrobeBalance.SPARSE
        if context.underrepresented_categories or WardrobeGapAnalyzer._find_duplicate_heavy_categories(
            context
        ):
            return WardrobeBalance.SKEWED
        return WardrobeBalance.BALANCED
