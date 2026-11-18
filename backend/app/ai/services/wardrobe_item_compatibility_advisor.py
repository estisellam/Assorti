"""Deterministic wardrobe compatibility analysis for new clothing items."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from app.ai.intelligence.color_utils import RELIABLE_PAIRINGS, is_neutral, normalize_color
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata
from app.ai.schemas.recommendation_constants import RecommendationPriority
from app.ai.schemas.structured_response import ItemRecommendationDetail, RecommendationExplanation
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.wardrobe_index.schemas import WardrobeIndex
from app.ai.wardrobe_intelligence.schemas import WardrobeAnalysis, WardrobeGap
from app.ai.wardrobe_intelligence.service import WardrobeIntelligenceService

Verdict = Literal["buy", "consider", "skip"]


@dataclass(frozen=True)
class WardrobeItemCompatibilityReport:
    """Structured compatibility analysis for a candidate garment."""

    verdict: Verdict
    pairing_count: int
    versatility_score: float
    fills_gap: bool
    gap_reason: str | None
    similar_owned_items: tuple[str, ...]
    pairing_highlights: tuple[str, ...]
    improved_areas: tuple[str, ...]
    narrative: str
    recommended_item_ids: tuple[UUID, ...]
    item_recommendations: tuple[ItemRecommendationDetail, ...]
    explanations: tuple[RecommendationExplanation, ...]


class WardrobeItemCompatibilityAdvisor:
    """Analyze how a candidate item fits an indexed wardrobe."""

    def __init__(
        self,
        *,
        intelligence_service: WardrobeIntelligenceService | None = None,
    ) -> None:
        self._intelligence = intelligence_service or WardrobeIntelligenceService()

    def build_report(
        self,
        *,
        candidate: ItemEvaluationMetadata,
        wardrobe_index: WardrobeIndex,
    ) -> WardrobeItemCompatibilityReport:
        """Produce deterministic wardrobe compatibility analysis."""
        analysis = self._intelligence.analyze(wardrobe_index)
        wardrobe_items = wardrobe_index.all_items()
        candidate_bucket = engine_bucket(candidate.category, candidate.description or candidate.category)
        candidate_color = normalize_color(candidate.color)

        similar_owned = self._find_similar_items(candidate, candidate_bucket, wardrobe_items)
        pairing_items, pairing_count = self._estimate_pairings(
            candidate_color=candidate_color,
            candidate_bucket=candidate_bucket,
            wardrobe_items=wardrobe_items,
        )
        fills_gap, gap_reason = self._assess_gap_fill(candidate_bucket, analysis.gaps)
        improved_areas = self._build_improved_areas(
            candidate=candidate,
            candidate_bucket=candidate_bucket,
            fills_gap=fills_gap,
            analysis=analysis,
        )
        versatility_score = self._estimate_versatility(
            pairing_count=pairing_count,
            wardrobe_size=len(wardrobe_items),
        )
        verdict = self._determine_verdict(
            pairing_count=pairing_count,
            fills_gap=fills_gap,
            similar_count=len(similar_owned),
        )
        pairing_highlights = tuple(
            f"{item.name} + {candidate.description or candidate.category}"
            for item in pairing_items[:4]
        )
        item_recommendations = self._build_item_recommendations(
            pairing_items=pairing_items,
            candidate=candidate,
            pairing_count=pairing_count,
            fills_gap=fills_gap,
        )
        explanations = (
            RecommendationExplanation(
                explanation=(
                    f"This item pairs with roughly {pairing_count} existing wardrobe paths "
                    f"and {'fills' if fills_gap else 'does not fill'} a current gap."
                ),
                generated_from=["wardrobe_intelligence"],
            ),
        )
        narrative = self._build_narrative(
            candidate=candidate,
            verdict=verdict,
            pairing_count=pairing_count,
            versatility_score=versatility_score,
            fills_gap=fills_gap,
            gap_reason=gap_reason,
            similar_owned=similar_owned,
            pairing_highlights=pairing_highlights,
            improved_areas=improved_areas,
        )
        return WardrobeItemCompatibilityReport(
            verdict=verdict,
            pairing_count=pairing_count,
            versatility_score=versatility_score,
            fills_gap=fills_gap,
            gap_reason=gap_reason,
            similar_owned_items=similar_owned,
            pairing_highlights=pairing_highlights,
            improved_areas=improved_areas,
            narrative=narrative,
            recommended_item_ids=tuple(item.id for item in pairing_items[:6]),
            item_recommendations=item_recommendations,
            explanations=explanations,
        )

    @staticmethod
    def _find_similar_items(
        candidate: ItemEvaluationMetadata,
        candidate_bucket: str,
        wardrobe_items: list[WardrobeItemContext],
    ) -> tuple[str, ...]:
        candidate_color = normalize_color(candidate.color)
        candidate_category = candidate.category.strip().lower()
        matches: list[str] = []
        for item in wardrobe_items:
            item_bucket = engine_bucket(item.category, item.name)
            if item_bucket != candidate_bucket and item.category.strip().lower() != candidate_category:
                continue
            item_color = normalize_color(item.color)
            if candidate_color and item_color and candidate_color == item_color:
                matches.append(item.name)
                continue
            if candidate.description and candidate.description.lower() in item.name.lower():
                matches.append(item.name)
        return tuple(dict.fromkeys(matches))

    @staticmethod
    def _estimate_pairings(
        *,
        candidate_color: str | None,
        candidate_bucket: str,
        wardrobe_items: list[WardrobeItemContext],
    ) -> tuple[list[WardrobeItemContext], int]:
        by_bucket: dict[str, list[WardrobeItemContext]] = {}
        for item in wardrobe_items:
            bucket = engine_bucket(item.category, item.name)
            by_bucket.setdefault(bucket, []).append(item)

        def compatible(item: WardrobeItemContext) -> bool:
            return WardrobeItemCompatibilityAdvisor._colors_pair_well(
                candidate_color,
                normalize_color(item.color),
            )

        pairing_items: list[WardrobeItemContext] = []
        pairing_count = 0

        if candidate_bucket == "top":
            compatible_bottoms = [item for item in by_bucket.get("bottom", []) if compatible(item)]
            compatible_dresses = [item for item in by_bucket.get("dress", []) if compatible(item)]
            shoe_count = max(1, len(by_bucket.get("shoe", [])))
            pairing_count = (len(compatible_bottoms) + len(compatible_dresses)) * shoe_count
            pairing_items.extend(compatible_bottoms[:4])
            pairing_items.extend(compatible_dresses[:2])
        elif candidate_bucket == "bottom":
            compatible_tops = [item for item in by_bucket.get("top", []) if compatible(item)]
            shoe_count = max(1, len(by_bucket.get("shoe", [])))
            pairing_count = len(compatible_tops) * shoe_count
            pairing_items.extend(compatible_tops[:6])
        elif candidate_bucket == "dress":
            shoe_count = max(1, len(by_bucket.get("shoe", [])))
            pairing_count = shoe_count
            pairing_items.extend(by_bucket.get("shoe", [])[:3])
        elif candidate_bucket == "shoe":
            core_paths = len(by_bucket.get("top", [])) * len(by_bucket.get("bottom", []))
            dress_paths = len(by_bucket.get("dress", []))
            pairing_count = core_paths + dress_paths
            pairing_items.extend(by_bucket.get("top", [])[:3])
            pairing_items.extend(by_bucket.get("bottom", [])[:3])
        elif candidate_bucket == "outer":
            compatible_tops = [item for item in by_bucket.get("top", []) if compatible(item)]
            pairing_count = len(compatible_tops) * max(1, len(by_bucket.get("bottom", [])))
            pairing_items.extend(compatible_tops[:6])
        else:
            pairing_count = max(1, len(wardrobe_items) // 4)
            pairing_items.extend(wardrobe_items[:4])

        return pairing_items, pairing_count

    @staticmethod
    def _colors_pair_well(color_a: str | None, color_b: str | None) -> bool:
        if not color_a or not color_b:
            return True
        if color_a == color_b:
            return True
        if is_neutral(color_a) or is_neutral(color_b):
            return True
        return frozenset({color_a, color_b}) in RELIABLE_PAIRINGS

    @staticmethod
    def _assess_gap_fill(
        candidate_bucket: str,
        gaps: list[WardrobeGap],
    ) -> tuple[bool, str | None]:
        for gap in gaps:
            if gap.bucket == candidate_bucket:
                return True, gap.reason
        return False, None

    @staticmethod
    def _estimate_versatility(*, pairing_count: int, wardrobe_size: int) -> float:
        if wardrobe_size == 0:
            return 0.0
        normalized = pairing_count / max(4, wardrobe_size)
        return round(min(1.0, normalized), 2)

    @staticmethod
    def _determine_verdict(
        *,
        pairing_count: int,
        fills_gap: bool,
        similar_count: int,
    ) -> Verdict:
        if similar_count >= 2:
            return "skip"
        if fills_gap and pairing_count >= 2:
            return "buy"
        if pairing_count >= 4 or (fills_gap and pairing_count >= 1):
            return "buy"
        if pairing_count >= 1:
            return "consider"
        return "skip"

    @staticmethod
    def _build_improved_areas(
        *,
        candidate: ItemEvaluationMetadata,
        candidate_bucket: str,
        fills_gap: bool,
        analysis: WardrobeAnalysis,
    ) -> tuple[str, ...]:
        areas: list[str] = []
        if fills_gap:
            areas.append("wardrobe gaps")
        if candidate_bucket in {"top", "bottom", "shoe"}:
            areas.append("outfit completion")
        if candidate.color and any(
            candidate.color.lower() in insight.observation.lower()
            for insight in analysis.color_insights
            if "missing" in insight.observation.lower() or "underrepresented" in insight.observation.lower()
        ):
            areas.append("color balance")
        if analysis.underused_opportunities:
            areas.append("underused pieces")
        return tuple(dict.fromkeys(areas))

    @staticmethod
    def _build_item_recommendations(
        *,
        pairing_items: list[WardrobeItemContext],
        candidate: ItemEvaluationMetadata,
        pairing_count: int,
        fills_gap: bool,
    ) -> tuple[ItemRecommendationDetail, ...]:
        recommendations: list[ItemRecommendationDetail] = []
        for index, item in enumerate(pairing_items[:6]):
            score = min(1.0, 0.45 + (0.08 * max(0, pairing_count - index)))
            recommendations.append(
                ItemRecommendationDetail(
                    item_id=item.id,
                    recommendation_score=round(score, 2),
                    confidence=0.82,
                    recommendation_priority=(
                        RecommendationPriority.HIGH if fills_gap else RecommendationPriority.MEDIUM
                    ),
                    match_factors=["color_harmony", "wardrobe_compatibility"],
                    explanation=f"Pairs well with your {candidate.description or candidate.category}.",
                    generated_from=["wardrobe_intelligence"],
                    colors_considered=[candidate.color] if candidate.color else [],
                )
            )
        return tuple(recommendations)

    @staticmethod
    def _build_narrative(
        *,
        candidate: ItemEvaluationMetadata,
        verdict: Verdict,
        pairing_count: int,
        versatility_score: float,
        fills_gap: bool,
        gap_reason: str | None,
        similar_owned: tuple[str, ...],
        pairing_highlights: tuple[str, ...],
        improved_areas: tuple[str, ...],
    ) -> str:
        label = candidate.description or f"{candidate.color} {candidate.category}".strip()
        verdict_text = {
            "buy": "worth adding",
            "consider": "worth considering carefully",
            "skip": "probably not essential",
        }[verdict]
        lines = [
            f"I've reviewed how {label} would fit your wardrobe — it looks {verdict_text}.",
            f"It would pair with roughly {pairing_count} existing outfit paths "
            f"(versatility score {versatility_score:.0%}).",
        ]
        if fills_gap and gap_reason:
            lines.append(f"It would help fill a gap: {gap_reason}")
        if similar_owned:
            lines.append(
                "You already own similar pieces: "
                + ", ".join(similar_owned[:3])
                + "."
            )
        if pairing_highlights:
            lines.append(
                "Strong pairings include "
                + "; ".join(pairing_highlights[:2])
                + "."
            )
        if improved_areas:
            lines.append(
                "It would most improve "
                + ", ".join(improved_areas[:3])
                + "."
            )
        return "\n\n".join(lines)
