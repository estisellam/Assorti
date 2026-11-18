"""Deterministic wardrobe analysis from Phase 5 wardrobe intelligence."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.ai.schemas.structured_response import RecommendationExplanation, ShoppingRecommendation
from app.ai.schemas.structured_response import WardrobeGapEntry
from app.ai.wardrobe_index.schemas import WardrobeIndex
from app.ai.wardrobe_intelligence.schemas import WardrobeAnalysis, WardrobeInsight
from app.ai.wardrobe_intelligence.service import WardrobeIntelligenceService
from app.ai.services.wardrobe_shopping_advisor import WardrobeShoppingAdvisor

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class WardrobeAnalysisReport:
    """Editorial wardrobe analysis derived from wardrobe intelligence."""

    narrative: str
    analysis: WardrobeAnalysis
    shopping_recommendations: tuple[ShoppingRecommendation, ...]
    gap_entries: tuple[WardrobeGapEntry, ...]
    explanations: tuple[RecommendationExplanation, ...]
    missing_categories: tuple[str, ...]


class WardrobeAnalysisAdvisor:
    """Build wardrobe analysis from WardrobeIntelligenceService."""

    def __init__(
        self,
        *,
        intelligence_service: WardrobeIntelligenceService | None = None,
        shopping_advisor: WardrobeShoppingAdvisor | None = None,
    ) -> None:
        self._intelligence = intelligence_service or WardrobeIntelligenceService()
        self._shopping_advisor = shopping_advisor or WardrobeShoppingAdvisor(
            intelligence_service=self._intelligence,
        )

    def build_report(
        self,
        wardrobe_index: WardrobeIndex,
        *,
        user_message: str = "",
    ) -> WardrobeAnalysisReport:
        """Analyze the wardrobe index and return structured wardrobe insights."""
        analysis = self._intelligence.analyze(wardrobe_index)
        shopping_recommendations = self._shopping_advisor.recommendations_from_analysis(analysis)
        gap_entries = self._shopping_advisor.gap_entries_from_analysis(analysis)
        capsule_requested = "capsule" in user_message.strip().lower()
        narrative = self._build_narrative(
            analysis,
            shopping_recommendations,
            capsule_requested=capsule_requested,
        )
        missing_categories = tuple(
            distribution.label
            for distribution in analysis.category_distribution
            if distribution.count == 0
        )
        explanations = self._build_explanations(analysis, gap_entries)
        logger.info(
            "wardrobe_analysis_advice total_items=%d insight_count=%d gap_count=%d "
            "shopping_count=%d capsule=%s",
            analysis.total_items,
            len(analysis.insights),
            len(analysis.gaps),
            len(shopping_recommendations),
            capsule_requested,
        )
        return WardrobeAnalysisReport(
            narrative=narrative,
            analysis=analysis,
            shopping_recommendations=shopping_recommendations,
            gap_entries=gap_entries,
            explanations=explanations,
            missing_categories=missing_categories,
        )

    @staticmethod
    def _build_explanations(
        analysis: WardrobeAnalysis,
        gap_entries: tuple[WardrobeGapEntry, ...],
    ) -> tuple[RecommendationExplanation, ...]:
        explanations: list[RecommendationExplanation] = []
        for insight in analysis.insights[:4]:
            explanations.append(
                RecommendationExplanation(
                    item_id=None,
                    outfit_id=None,
                    explanation=f"{insight.title}: {insight.observation}",
                )
            )
        for entry in gap_entries[:2]:
            explanations.append(
                RecommendationExplanation(
                    item_id=None,
                    outfit_id=None,
                    explanation=entry.description,
                )
            )
        return tuple(explanations)

    @staticmethod
    def _build_narrative(
        analysis: WardrobeAnalysis,
        shopping_recommendations: tuple[ShoppingRecommendation, ...],
        *,
        capsule_requested: bool,
    ) -> str:
        if analysis.total_items == 0:
            return (
                "Your wardrobe doesn't have catalogued pieces yet, so there isn't much to analyze. "
                "Start with a neutral top, a versatile bottom, and comfortable shoes — "
                "those three pieces unlock the most outfit combinations."
            )

        lines = [
            (
                f"I've reviewed your {analysis.total_items} catalogued pieces "
                "and mapped the balance across categories, color, and occasion coverage."
            ),
            "",
        ]

        distribution = WardrobeAnalysisAdvisor._format_distribution(analysis)
        if distribution:
            lines.append(f"Category balance: {distribution}.")
            lines.append("")

        insight_lines = WardrobeAnalysisAdvisor._format_insights(analysis.insights[:5])
        if insight_lines:
            lines.append("Key observations:")
            lines.extend(insight_lines)
            lines.append("")

        if analysis.gaps:
            lines.append("Gaps worth addressing:")
            for gap in analysis.gaps[:4]:
                lines.append(f"- {gap.label}: {gap.reason}")
            lines.append("")

        if capsule_requested:
            capsule_lines = WardrobeAnalysisAdvisor._format_capsule_guidance(analysis)
            if capsule_lines:
                lines.append("Capsule direction:")
                lines.extend(capsule_lines)
                lines.append("")

        if shopping_recommendations:
            lines.append("Highest-impact additions:")
            for index, recommendation in enumerate(shopping_recommendations[:3], start=1):
                lines.append(
                    f"{index}. {recommendation.suggestion} — {recommendation.reasoning}"
                )

        return "\n".join(line for line in lines if line is not None).strip()

    @staticmethod
    def _format_distribution(analysis: WardrobeAnalysis) -> str:
        if not analysis.category_distribution:
            return ""
        populated = [
            f"{entry.label} ({entry.count})"
            for entry in analysis.category_distribution
            if entry.count > 0
        ]
        return ", ".join(populated[:6])

    @staticmethod
    def _format_insights(insights: list[WardrobeInsight]) -> list[str]:
        return [f"- {insight.title}: {insight.observation}" for insight in insights]

    @staticmethod
    def _format_capsule_guidance(analysis: WardrobeAnalysis) -> list[str]:
        lines: list[str] = []
        if analysis.versatile_garment_ids:
            lines.append(
                f"- Anchor on your most versatile pieces — you have "
                f"{len(analysis.versatile_garment_ids)} strong mix-and-match candidates."
            )
        essentials = [
            priority.label
            for priority in analysis.shopping_priorities[:3]
            if priority.impact_score >= 6.5
        ]
        if essentials:
            lines.append(
                "- Core additions to tighten the capsule: "
                + ", ".join(essentials)
                + "."
            )
        elif analysis.gaps:
            lines.append(
                "- Start with the missing essentials above before adding trend pieces."
            )
        return lines
