"""Deterministic shopping advice from Phase 5 wardrobe intelligence."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.schemas.recommendation_constants import (
    EstimatedImpact,
    RecommendationPriority,
    WardrobeGapType,
)
from app.ai.schemas.structured_response import ShoppingRecommendation, WardrobeGapEntry
from app.ai.wardrobe_index.schemas import WardrobeIndex
from app.ai.wardrobe_intelligence.schemas import ShoppingPriority, WardrobeAnalysis
from app.ai.wardrobe_intelligence.service import WardrobeIntelligenceService


@dataclass(frozen=True)
class WardrobeShoppingReport:
    """Editorial shopping advice derived from wardrobe analysis."""

    narrative: str
    shopping_recommendations: tuple[ShoppingRecommendation, ...]
    gap_entries: tuple[WardrobeGapEntry, ...]
    analysis: WardrobeAnalysis


class WardrobeShoppingAdvisor:
    """Build shopping recommendations from WardrobeIntelligenceService."""

    def __init__(
        self,
        *,
        intelligence_service: WardrobeIntelligenceService | None = None,
    ) -> None:
        self._intelligence = intelligence_service or WardrobeIntelligenceService()

    def build_report(self, wardrobe_index: WardrobeIndex) -> WardrobeShoppingReport:
        """Analyze the wardrobe index and return prioritized shopping advice."""
        analysis = self._intelligence.analyze(wardrobe_index)
        recommendations = self.recommendations_from_analysis(analysis)
        gap_entries = self.gap_entries_from_analysis(analysis)
        narrative = self._build_narrative(analysis, recommendations)
        return WardrobeShoppingReport(
            narrative=narrative,
            shopping_recommendations=recommendations,
            gap_entries=gap_entries,
            analysis=analysis,
        )

    def recommendations_from_analysis(
        self,
        analysis: WardrobeAnalysis,
    ) -> tuple[ShoppingRecommendation, ...]:
        """Convert wardrobe analysis shopping priorities to structured recommendations."""
        return self._to_shopping_recommendations(analysis)

    def gap_entries_from_analysis(
        self,
        analysis: WardrobeAnalysis,
    ) -> tuple[WardrobeGapEntry, ...]:
        """Convert wardrobe analysis gaps and balance insights to gap entries."""
        return self._to_gap_entries(analysis)

    def _to_shopping_recommendations(
        self,
        analysis: WardrobeAnalysis,
    ) -> tuple[ShoppingRecommendation, ...]:
        recommendations: list[ShoppingRecommendation] = []
        for priority in analysis.shopping_priorities[:5]:
            recommendations.append(self._priority_to_recommendation(priority))
        return tuple(recommendations)

    @staticmethod
    def _priority_to_recommendation(priority: ShoppingPriority) -> ShoppingRecommendation:
        rec_priority = (
            RecommendationPriority.HIGH
            if priority.impact_score >= 8.0
            else RecommendationPriority.MEDIUM
            if priority.impact_score >= 6.5
            else RecommendationPriority.LOW
        )
        impact = (
            EstimatedImpact.HIGH
            if priority.impact_score >= 8.0
            else EstimatedImpact.MEDIUM
            if priority.impact_score >= 6.5
            else EstimatedImpact.LOW
        )
        category = priority.related_buckets[0] if priority.related_buckets else None
        return ShoppingRecommendation(
            suggestion=priority.label,
            reasoning=priority.explanation,
            category=category,
            priority=rec_priority,
            estimated_impact=impact,
            generated_from=["wardrobe_intelligence"],
        )

    @staticmethod
    def _to_gap_entries(analysis: WardrobeAnalysis) -> tuple[WardrobeGapEntry, ...]:
        entries: list[WardrobeGapEntry] = []
        for gap in analysis.gaps[:6]:
            entries.append(
                WardrobeGapEntry(
                    gap_type=WardrobeGapType.MISSING_CATEGORY,
                    description=gap.reason,
                    severity=RecommendationPriority.MEDIUM,
                    category=gap.bucket,
                    title=gap.label,
                )
            )
        for insight in analysis.balance_insights[:2]:
            entries.append(
                WardrobeGapEntry(
                    gap_type=WardrobeGapType.WARDROBE_BALANCE,
                    description=insight.observation,
                    severity=RecommendationPriority.MEDIUM,
                    title=insight.title,
                )
            )
        return tuple(entries)

    @staticmethod
    def _build_narrative(
        analysis: WardrobeAnalysis,
        recommendations: tuple[ShoppingRecommendation, ...],
    ) -> str:
        if analysis.total_items == 0:
            return (
                "Your wardrobe is empty, so the first step is building core pieces — "
                "a versatile top, a bottom you can dress up or down, and comfortable shoes."
            )
        if not recommendations:
            return (
                "Your wardrobe already covers the essentials well. "
                "I'd focus on wearing what you have before adding anything new."
            )

        lead = (
            "I've reviewed your wardrobe balance and these additions would have the most impact."
        )
        lines = [lead, ""]
        for index, recommendation in enumerate(recommendations[:3], start=1):
            lines.append(
                f"{index}. {recommendation.suggestion} — {recommendation.reasoning}"
            )
        if len(recommendations) > 3:
            lines.append("")
            lines.append(
                f"I have {len(recommendations) - 3} more considered suggestions if you'd like to go deeper."
            )
        return "\n".join(lines)
