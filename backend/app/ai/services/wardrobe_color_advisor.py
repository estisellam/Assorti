"""Deterministic wardrobe color analysis for Adèle."""

from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from app.ai.intelligence.color_utils import (
    ANALOGOUS_GROUPS,
    COMPLEMENTARY_PAIRS,
    COOL_COLORS,
    RELIABLE_PAIRINGS,
    WARM_COLORS,
    is_colorful_garment,
    is_neutral,
    normalize_color,
    normalize_colors,
)
from app.ai.schemas.structured_response import FollowUpSuggestion, WardrobeGapEntry
from app.ai.schemas.wardrobe_context import WardrobeContext
from app.ai.wardrobe_index.schemas import WardrobeIndex
from app.ai.wardrobe_intelligence.schemas import WardrobeAnalysis, WardrobeInsight
from app.ai.wardrobe_intelligence.service import WardrobeIntelligenceService

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ColorRecommendation:
    """One missing colour with a wardrobe-specific explanation."""

    color: str
    reason: str


@dataclass(frozen=True)
class WardrobeColorReport:
    """Editorial wardrobe color analysis."""

    narrative: str
    dominant_colors: tuple[str, ...]
    missing_colors: tuple[str, ...]
    balance_label: str
    harmony_notes: tuple[str, ...]
    recommendations: tuple[str, ...]
    color_distribution: dict[str, int]
    missing_color_families: tuple[str, ...]
    color_recommendations: tuple[ColorRecommendation, ...] = ()


class WardrobeColorAdvisor:
    """Analyze wardrobe colors from WardrobeIndex and wardrobe intelligence."""

    def __init__(
        self,
        *,
        intelligence_service: WardrobeIntelligenceService | None = None,
    ) -> None:
        self._intelligence = intelligence_service or WardrobeIntelligenceService()

    def build_report(
        self,
        wardrobe_context: WardrobeContext,
        *,
        wardrobe_index: WardrobeIndex | None = None,
    ) -> WardrobeColorReport:
        """Build a palette report from the complete wardrobe index when available."""
        analysis = (
            self._intelligence.analyze(wardrobe_index)
            if wardrobe_index is not None
            else None
        )
        normalized_counts = self._build_color_distribution(
            wardrobe_context=wardrobe_context,
            wardrobe_index=wardrobe_index,
        )

        if not normalized_counts:
            report = WardrobeColorReport(
                narrative=(
                    "Your wardrobe doesn't have enough color metadata yet for a full palette analysis. "
                    "Once your pieces are tagged, I can map your dominant tones and recommend accents."
                ),
                dominant_colors=(),
                missing_colors=(),
                balance_label="unknown",
                harmony_notes=(),
                recommendations=("Add color notes to your wardrobe items for a richer analysis.",),
                color_distribution={},
                missing_color_families=(),
            )
            self._log_summary(report, analysis=analysis)
            return report

        sorted_colors = sorted(normalized_counts.items(), key=lambda pair: (-pair[1], pair[0]))
        dominant = tuple(color.title() for color, _count in sorted_colors[:5])
        balance_label = self._classify_balance(normalized_counts)
        color_insights = analysis.color_insights if analysis is not None else ()
        missing_families = self._missing_color_families(
            normalized_counts,
            balance_label,
            color_insights,
        )
        color_recommendations = self._suggest_missing_colors(
            normalized_counts,
            balance_label,
            color_insights,
        )
        missing = tuple(recommendation.color for recommendation in color_recommendations)
        harmony = self._harmony_notes(normalized_counts, dominant_color=self._dominant_color(normalized_counts))
        recommendations = self._recommendations(
            balance_label,
            color_recommendations,
            color_insights,
        )
        total_items = (
            wardrobe_index.total_items
            if wardrobe_index is not None
            else wardrobe_context.wardrobe_summary.total_items
        )
        narrative = self._compose_narrative(
            dominant=dominant,
            balance_label=balance_label,
            missing=missing,
            harmony=harmony,
            recommendations=recommendations,
            total_items=total_items,
            color_insights=color_insights,
            color_recommendations=color_recommendations,
        )
        report = WardrobeColorReport(
            narrative=narrative,
            dominant_colors=dominant,
            missing_colors=missing,
            balance_label=balance_label,
            harmony_notes=harmony,
            recommendations=recommendations,
            color_distribution=dict(normalized_counts),
            missing_color_families=missing_families,
            color_recommendations=color_recommendations,
        )
        self._log_summary(report, analysis=analysis)
        return report

    def build_gap_entries(self, report: WardrobeColorReport) -> list[WardrobeGapEntry]:
        """Convert missing colors into structured wardrobe gap entries."""
        entries: list[WardrobeGapEntry] = []
        recommendations = report.color_recommendations or tuple(
            ColorRecommendation(color=color, reason="")
            for color in report.missing_colors
        )
        for recommendation in recommendations[:3]:
            description = recommendation.reason or (
                f"{recommendation.color.title()} would extend your current palette."
            )
            entries.append(
                WardrobeGapEntry(
                    gap_type="color_imbalance",
                    title=f"Consider {recommendation.color.title()}",
                    description=description,
                    color=recommendation.color,
                )
            )
        return entries

    def follow_up_suggestions(self) -> list[FollowUpSuggestion]:
        """Intent-specific follow-up chips for color advice."""
        return [
            FollowUpSuggestion(label="Missing colors", message="Show me the most important missing colors in my wardrobe."),
            FollowUpSuggestion(label="Best combinations", message="What are the best color combinations from my wardrobe?"),
            FollowUpSuggestion(label="Skin tone palettes", message="Which colors in my wardrobe would suit my complexion best?"),
            FollowUpSuggestion(label="Seasonal palettes", message="Suggest seasonal color palettes based on my wardrobe."),
            FollowUpSuggestion(label="Statement colors", message="Which statement colors would elevate my current wardrobe?"),
            FollowUpSuggestion(label="Neutral wardrobe", message="How neutral is my wardrobe, and should I add more color?"),
            FollowUpSuggestion(label="Accent colors", message="What accent colors should I introduce next?"),
            FollowUpSuggestion(label="Color mistakes", message="Are there any color clashes or redundancies in my wardrobe?"),
        ]

    def _build_color_distribution(
        self,
        *,
        wardrobe_context: WardrobeContext,
        wardrobe_index: WardrobeIndex | None,
    ) -> dict[str, int]:
        if wardrobe_index is not None:
            counts = Counter(
                normalize_color(item.color) or (item.color or "").strip().lower()
                for item in wardrobe_index.all_items()
                if item.color
            )
            return {color: count for color, count in counts.items() if color}

        distribution = wardrobe_context.color_distribution
        if not distribution:
            colors_from_items = [
                item.color
                for item in wardrobe_context.wardrobe_items
                if item.color
            ]
            counts = Counter(normalize_color(color) or color.lower() for color in colors_from_items)
            return dict(counts)

        normalized_counts: dict[str, int] = {}
        for entry in distribution:
            color = normalize_color(entry.color) or entry.color.strip().lower()
            if color:
                normalized_counts[color] = normalized_counts.get(color, 0) + int(entry.count)
        return normalized_counts

    @staticmethod
    def _log_summary(
        report: WardrobeColorReport,
        *,
        analysis: WardrobeAnalysis | None,
    ) -> None:
        logger.info(
            "wardrobe_color_advice "
            "distribution=%s dominant_colors=%s missing_families=%s recommendations=%s "
            "balance=%s wardrobe_analysis_used=%s insight_count=%d",
            report.color_distribution,
            list(report.dominant_colors),
            list(report.missing_color_families),
            list(report.missing_colors),
            report.balance_label,
            analysis is not None,
            len(analysis.color_insights) if analysis is not None else 0,
        )

    def _classify_balance(self, counts: dict[str, int]) -> str:
        total = sum(counts.values())
        if total == 0:
            return "unknown"
        neutral_count = sum(count for color, count in counts.items() if is_neutral(color))
        warm_count = sum(count for color, count in counts.items() if color in WARM_COLORS)
        cool_count = sum(count for color, count in counts.items() if color in COOL_COLORS)
        colorful_count = sum(
            count for color, count in counts.items() if is_colorful_garment(color)
        )
        neutral_ratio = neutral_count / total
        if neutral_ratio >= 0.72:
            return "mostly neutral"
        if colorful_count / total >= 0.35:
            return "colorful"
        if len(counts) <= 3:
            return "monochromatic"
        if warm_count > cool_count * 1.35:
            return "warm"
        if cool_count > warm_count * 1.35:
            return "cool"
        return "balanced"

    def _missing_color_families(
        self,
        counts: dict[str, int],
        balance_label: str,
        color_insights: tuple[WardrobeInsight, ...] | list[WardrobeInsight],
    ) -> tuple[str, ...]:
        families: list[str] = []
        for insight in color_insights:
            text = f"{insight.title} {insight.observation}".lower()
            if "light" in text:
                families.append("light_neutrals")
            if "neutral" in text:
                families.append("accent_contrast")
        if balance_label == "warm":
            families.append("cool_accents")
        elif balance_label == "cool":
            families.append("warm_accents")
        elif balance_label == "mostly neutral":
            families.append("controlled_accents")
        elif balance_label == "colorful":
            families.append("anchoring_neutrals")
        elif balance_label == "monochromatic":
            families.append("value_contrast")
        return tuple(dict.fromkeys(families))

    def _suggest_missing_colors(
        self,
        counts: dict[str, int],
        balance_label: str,
        color_insights: tuple[WardrobeInsight, ...] | list[WardrobeInsight],
    ) -> tuple[ColorRecommendation, ...]:
        owned = {normalize_color(color) or color for color in counts}
        scored: dict[str, tuple[float, str]] = {}
        dominant = self._dominant_color(counts)

        def propose(color: str, score: float, reason: str) -> None:
            normalized = normalize_color(color) or color
            if normalized in owned:
                return
            current = scored.get(normalized)
            if current is None or score > current[0]:
                scored[normalized] = (score, reason)

        for insight in color_insights:
            text = f"{insight.title} {insight.observation}".lower()
            if "light" in text:
                insight_reason = insight.reasoning or insight.observation
                for color in ("ivory", "cream", "powder pink"):
                    propose(
                        color,
                        9.0,
                        (
                            f"{color.title()} would add light contrast — "
                            f"{insight_reason.rstrip('.')}."
                        ),
                    )
            if "neutral" in text and balance_label == "mostly neutral":
                self._propose_for_dominant_neutral(dominant, propose)

        for left, right in COMPLEMENTARY_PAIRS:
            if dominant == left:
                propose(
                    right,
                    7.5,
                    (
                        f"{right.title()} complements your dominant {dominant.title()} pieces "
                        "and creates confident contrast."
                    ),
                )
            elif dominant == right:
                propose(
                    left,
                    7.5,
                    (
                        f"{left.title()} complements your dominant {dominant.title()} pieces "
                        "and creates confident contrast."
                    ),
                )

        if balance_label == "mostly neutral":
            self._propose_for_dominant_neutral(dominant, propose)
        elif balance_label == "warm":
            for color in ("cobalt", "sage green", "forest green"):
                propose(
                    color,
                    8.0,
                    f"A cool accent like {color} would balance your warm-heavy palette.",
                )
        elif balance_label == "cool":
            for color in ("camel", "rust", "terracotta"):
                propose(
                    color,
                    8.0,
                    f"A warm accent like {color} would soften your cool-leaning palette.",
                )
        elif balance_label == "colorful":
            for color in ("ivory", "black", "taupe"):
                propose(
                    color,
                    7.5,
                    f"{color.title()} would anchor your expressive palette and keep outfits grounded.",
                )
        elif balance_label == "monochromatic":
            for group in ANALOGOUS_GROUPS:
                if dominant in group:
                    for color in group:
                        if color != dominant:
                            propose(
                                color,
                                7.0,
                                (
                                    f"{color.title()} stays within your {dominant.title()} colour family "
                                    "while adding tonal depth."
                                ),
                            )

        ranked = sorted(scored.items(), key=lambda item: (-item[1][0], item[0]))
        return tuple(
            ColorRecommendation(color=color, reason=reason)
            for color, (_score, reason) in ranked[:4]
        )

    @staticmethod
    def _dominant_color(counts: dict[str, int]) -> str | None:
        if not counts:
            return None
        return max(counts.items(), key=lambda item: item[1])[0]

    @staticmethod
    def _propose_for_dominant_neutral(
        dominant: str | None,
        propose: Callable[[str, float, str], None],
    ) -> None:
        if dominant in {"black", "charcoal", "grey", "gray"}:
            propose(
                "burgundy",
                8.5,
                f"Burgundy introduces rich contrast against your {dominant}-heavy foundation.",
            )
            propose(
                "camel",
                8.0,
                f"Camel softens a {dominant}-led neutral wardrobe without losing polish.",
            )
        elif dominant == "navy":
            propose(
                "camel",
                8.5,
                "Camel complements your dominant navy pieces and adds warmth to a cool base.",
            )
            propose(
                "rust",
                7.5,
                "Rust pairs naturally with navy and gives your palette an earthy accent.",
            )
        elif dominant in {"white", "ivory", "cream"}:
            propose(
                "navy",
                8.0,
                f"Navy gives structure to your {dominant}-led wardrobe and sharpens everyday outfits.",
            )
            propose(
                "camel",
                7.5,
                f"Camel adds warmth alongside your light {dominant} foundation.",
            )
        elif dominant in {"beige", "taupe", "camel"}:
            propose(
                "forest green",
                7.5,
                f"Forest green deepens your {dominant} neutrals with a refined natural accent.",
            )
            propose(
                "burgundy",
                7.0,
                f"Burgundy adds depth to a {dominant}-based palette without feeling loud.",
            )
        else:
            propose(
                "camel",
                7.0,
                "Camel is a versatile warm neutral that works with most existing foundations.",
            )
            propose(
                "sage green",
                6.5,
                "Sage green adds a muted accent that pairs easily with restrained palettes.",
            )

    def _harmony_notes(
        self,
        counts: dict[str, int],
        *,
        dominant_color: str | None,
    ) -> tuple[str, ...]:
        owned = set(normalize_colors(list(counts.keys())))
        notes: list[str] = []
        for left, right in COMPLEMENTARY_PAIRS:
            if left in owned and right in owned:
                notes.append(f"{left.title()} and {right.title()} create confident complementary contrast.")
        for group in ANALOGOUS_GROUPS:
            overlap = owned.intersection(group)
            if len(overlap) >= 2:
                joined = ", ".join(color.title() for color in sorted(overlap))
                notes.append(f"{joined} sit beautifully as an analogous palette.")
        for pair in RELIABLE_PAIRINGS:
            if pair.issubset(owned):
                colors = " and ".join(color.title() for color in sorted(pair))
                notes.append(f"{colors} is a refined pairing already present in your wardrobe.")
        if not notes:
            if dominant_color:
                notes.append(
                    f"Your {dominant_color.title()} foundation gives you a strong base for layered accent colours."
                )
            else:
                notes.append("Your current colours provide a versatile canvas for layered combinations.")
        return tuple(notes[:4])

    def _recommendations(
        self,
        balance_label: str,
        color_recommendations: tuple[ColorRecommendation, ...],
        color_insights: tuple[WardrobeInsight, ...] | list[WardrobeInsight],
    ) -> tuple[str, ...]:
        recs: list[str] = []
        for insight in color_insights[:1]:
            if insight.reasoning:
                recs.append(insight.reasoning)
            elif insight.observation:
                recs.append(insight.observation)
        if balance_label == "mostly neutral" and not recs:
            recs.append("Your neutral foundation already supports many outfit combinations.")
        for recommendation in color_recommendations[:2]:
            recs.append(recommendation.reason)
        if balance_label == "colorful" and len(recs) < 3:
            recs.append("Anchor bold pieces with a grounding neutral to keep the look editorial.")
        if balance_label == "monochromatic" and len(recs) < 3:
            recs.append("Vary texture and silhouette to keep a narrow palette feeling intentional.")
        return tuple(recs[:4])

    def _compose_narrative(
        self,
        *,
        dominant: tuple[str, ...],
        balance_label: str,
        missing: tuple[str, ...],
        harmony: tuple[str, ...],
        recommendations: tuple[str, ...],
        total_items: int,
        color_insights: tuple[WardrobeInsight, ...] | list[WardrobeInsight],
        color_recommendations: tuple[ColorRecommendation, ...],
    ) -> str:
        sections: list[str] = []
        if dominant:
            joined = ", ".join(dominant)
            sections.append(f"**Dominant colors:** Your wardrobe leans toward {joined}.")
        balance_text = self._balance_narrative(
            balance_label=balance_label,
            dominant=dominant,
            color_insights=color_insights,
        )
        sections.append(f"**Color balance:** {balance_text}")
        if color_insights:
            insight_lines = []
            for insight in color_insights[:3]:
                detail = insight.reasoning or insight.observation
                insight_lines.append(f"{insight.title}: {detail}")
            sections.append("**Wardrobe color insights:** " + " ".join(insight_lines))
        if color_recommendations:
            missing_lines = [
                f"- {recommendation.color.title()}: {recommendation.reason}"
                for recommendation in color_recommendations[:4]
            ]
            sections.append("**Missing colors:**\n" + "\n".join(missing_lines))
        elif missing:
            sections.append(
                "**Missing colors:** "
                + ", ".join(color.title() for color in missing)
            )
        if harmony:
            sections.append("**Color harmony:** " + " ".join(harmony[:2]))
        if recommendations:
            sections.append("**Recommendations:** " + " ".join(recommendations[:2]))
        if total_items:
            sections.append(
                f"This analysis draws on {total_items} pieces already in your wardrobe — "
                "no further color inventory is needed."
            )
        return "\n\n".join(sections)

    @staticmethod
    def _balance_narrative(
        *,
        balance_label: str,
        dominant: tuple[str, ...],
        color_insights: tuple[WardrobeInsight, ...] | list[WardrobeInsight],
    ) -> str:
        dominant_label = ", ".join(dominant[:3]) if dominant else "your current palette"
        insight_hint = next(
            (insight.observation for insight in color_insights if insight.category == "color"),
            None,
        )
        templates = {
            "mostly neutral": (
                f"With {dominant_label} leading, the wardrobe is mostly neutral — "
                "calm, versatile, and easy to combine."
            ),
            "warm": (
                f"{dominant_label} anchor a warm palette built around earthy, sun-lit tones."
            ),
            "cool": (
                f"{dominant_label} anchor a cool-leaning palette grounded in blues, greens, and jewel tones."
            ),
            "monochromatic": (
                f"The palette is monochromatic, centred on {dominant_label} and closely related hues."
            ),
            "colorful": (
                f"{dominant_label} sit among expressive statement colours throughout the wardrobe."
            ),
            "balanced": (
                f"{dominant_label} show a well-distributed mix of neutrals and accent tones."
            ),
        }
        base = templates.get(balance_label, f"{dominant_label} give the wardrobe a distinctive character.")
        if insight_hint and insight_hint not in base:
            return f"{base} {insight_hint}"
        return base
