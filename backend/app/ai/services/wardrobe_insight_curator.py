"""Curate, deduplicate, rank, and personalize wardrobe insights and shopping advice."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.schemas.recommendation_constants import RecommendationPriority, WardrobeGapType
from app.ai.schemas.structured_response import (
    ShoppingRecommendation,
    WardrobeGapAnalysis,
    WardrobeGapEntry,
)
from app.ai.schemas.wardrobe_context import WardrobeContext, WardrobeItemContext

_NEUTRAL_COLORS = frozenset(
    {"white", "cream", "beige", "black", "navy", "grey", "gray", "neutral", "ivory", "tan", "camel", "brown"}
)
_SEVERITY_RANK = {
    RecommendationPriority.HIGH: 3,
    RecommendationPriority.MEDIUM: 2,
    RecommendationPriority.LOW: 1,
}
_TOP_INSIGHT_LIMIT = 5
_TOP_SHOPPING_LIMIT = 3


@dataclass(frozen=True)
class CuratedWardrobeInsights:
    """Ranked wardrobe insights ready for presentation."""

    analysis: WardrobeGapAnalysis
    displayed_count: int
    total_count: int
    overflow_count: int


def _normalize_gap_type(gap_type: WardrobeGapType | str) -> str:
    if hasattr(gap_type, "value"):
        return str(gap_type.value).lower().replace("-", "_")
    return str(gap_type).lower().replace("-", "_")


class WardrobeInsightCurator:
    """Turn raw gap analysis into editorial, wardrobe-aware recommendations."""

    def curate_gaps(
        self,
        analysis: WardrobeGapAnalysis,
        *,
        context: WardrobeContext,
    ) -> CuratedWardrobeInsights:
        """Deduplicate, personalize, rank, and limit wardrobe insight cards."""
        merged = self._merge_similar_gaps(list(analysis.gaps))
        personalized = [self._personalize_gap(gap, context=context) for gap in merged]
        ranked = sorted(
            personalized,
            key=lambda gap: (
                _SEVERITY_RANK.get(gap.severity, 1),
                self._gap_type_rank(gap.gap_type),
            ),
            reverse=True,
        )
        total_count = len(ranked)
        displayed = ranked[:_TOP_INSIGHT_LIMIT]

        curated_analysis = analysis.model_copy(
            update={
                "gaps": displayed,
                "missing_seasonal_items": [
                    gap
                    for gap in displayed
                    if _normalize_gap_type(gap.gap_type) == WardrobeGapType.MISSING_SEASONAL.value
                ],
                "color_imbalances": [
                    gap
                    for gap in displayed
                    if _normalize_gap_type(gap.gap_type) == WardrobeGapType.COLOR_IMBALANCE.value
                ],
                "total_insight_count": total_count,
                "insight_overflow_count": 0,
            }
        )
        return CuratedWardrobeInsights(
            analysis=curated_analysis,
            displayed_count=len(displayed),
            total_count=total_count,
            overflow_count=0,
        )

    def curate_shopping(
        self,
        recommendations: list[ShoppingRecommendation],
        *,
        context: WardrobeContext,
    ) -> list[ShoppingRecommendation]:
        """Filter impossible purchases and rank shopping advice by impact."""
        owned = self._owned_garment_index(context)
        filtered: list[ShoppingRecommendation] = []
        seen_suggestions: set[str] = set()

        for recommendation in recommendations:
            normalized = recommendation.suggestion.strip().lower()
            if normalized in seen_suggestions:
                continue
            if self._already_owned(recommendation, owned):
                continue
            seen_suggestions.add(normalized)
            filtered.append(self._personalize_shopping(recommendation, context=context))

        filtered.sort(
            key=lambda entry: _SEVERITY_RANK.get(entry.priority or RecommendationPriority.MEDIUM, 1),
            reverse=True,
        )
        return filtered[:_TOP_SHOPPING_LIMIT]

    def _merge_similar_gaps(self, gaps: list[WardrobeGapEntry]) -> list[WardrobeGapEntry]:
        """Merge gaps that would produce duplicate insight cards."""
        merged: list[WardrobeGapEntry] = []
        seasonal: list[WardrobeGapEntry] = []
        seen_keys: set[str] = set()

        for gap in gaps:
            gap_type = _normalize_gap_type(gap.gap_type)
            if gap_type == WardrobeGapType.MISSING_SEASONAL.value:
                seasonal.append(gap)
                continue

            key = self._dedupe_key(gap)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            merged.append(gap)

        if seasonal:
            merged.append(self._merge_seasonal_gaps(seasonal))

        balance_gaps = [
            gap for gap in merged if _normalize_gap_type(gap.gap_type) == WardrobeGapType.WARDROBE_BALANCE.value
        ]
        if len(balance_gaps) > 1:
            merged = [gap for gap in merged if gap not in balance_gaps[1:]]

        return merged

    @staticmethod
    def _dedupe_key(gap: WardrobeGapEntry) -> str:
        gap_type = _normalize_gap_type(gap.gap_type)
        if gap.category:
            return f"{gap_type}:{gap.category.strip().lower()}"
        if gap.color:
            return f"{gap_type}:{gap.color.strip().lower()}"
        return gap_type

    @staticmethod
    def _merge_seasonal_gaps(seasonal: list[WardrobeGapEntry]) -> WardrobeGapEntry:
        missing = sorted(
            {
                (entry.season or "season").strip().lower().replace("fall", "autumn")
                for entry in seasonal
            }
        )
        readable = ", ".join(season.replace("_", " ").title() for season in missing[:3])
        severity = max(
            (entry.severity for entry in seasonal),
            key=lambda value: _SEVERITY_RANK.get(value, 1),
            default=RecommendationPriority.MEDIUM,
        )
        return WardrobeGapEntry(
            gap_type=WardrobeGapType.MISSING_SEASONAL,
            season=missing[0] if len(missing) == 1 else None,
            description=f"Your wardrobe is light on dedicated {readable} pieces.",
            severity=severity,
        )

    def _personalize_gap(
        self,
        gap: WardrobeGapEntry,
        *,
        context: WardrobeContext,
    ) -> WardrobeGapEntry:
        gap_type = _normalize_gap_type(gap.gap_type)
        items = self._all_items(context)
        title, recommendation, action_label, action_prompt = self._editorial_copy(
            gap_type,
            gap=gap,
            items=items,
            context=context,
        )
        return gap.model_copy(
            update={
                "description": recommendation,
                "title": title,
                "action_label": action_label,
                "action_prompt": action_prompt,
            }
        )

    def _personalize_shopping(
        self,
        recommendation: ShoppingRecommendation,
        *,
        context: WardrobeContext,
    ) -> ShoppingRecommendation:
        items = self._all_items(context)
        tops = self._items_in_categories(items, ("top", "shirt", "blouse", "tee", "knit", "sweater"))
        category = (recommendation.category or "").strip().lower()
        suggestion = recommendation.suggestion.strip()

        reasoning = recommendation.reasoning.strip()
        if category in {"bottom", "bottoms", "trouser", "trousers", "pant", "pants"} and tops:
            top_names = ", ".join(item.name for item in tops[:2])
            reasoning = (
                f"A versatile {suggestion.lower()} would unlock more combinations with {top_names}."
            )
        elif not reasoning or self._looks_generic(reasoning):
            reasoning = f"{suggestion} would extend what you already own and make daily dressing easier."

        return recommendation.model_copy(
            update={
                "reasoning": reasoning.rstrip(".") + ".",
                "action_label": "Build outfits with what I own",
                "action_prompt": f"Build me outfits using my current wardrobe and a new {suggestion.lower()}.",
            }
        )

    def _editorial_copy(
        self,
        gap_type: str,
        *,
        gap: WardrobeGapEntry,
        items: list[WardrobeItemContext],
        context: WardrobeContext,
    ) -> tuple[str, str, str, str]:
        dominant_colors = self._dominant_colors(context)
        neutral_heavy = self._is_neutral_heavy(dominant_colors)
        tops = self._items_in_categories(items, ("top", "shirt", "blouse", "tee", "knit", "sweater", "blouse"))

        if gap_type == WardrobeGapType.COLOR_IMBALANCE.value:
            accent = self._suggested_accent_color(dominant_colors)
            if neutral_heavy:
                return (
                    f"Balance your {self._palette_label(dominant_colors)} palette",
                    f"Add one {accent} piece to give your mostly neutral wardrobe more depth.",
                    "Show matching wardrobe items",
                    "Show me wardrobe pieces that would balance my current colors.",
                )
            dominant = gap.color or (dominant_colors[0] if dominant_colors else "this color")
            return (
                f"Soften the weight of {dominant.lower()}",
                f"Your wardrobe leans heavily on {dominant.lower()} — a contrasting accent would open more combinations.",
                "Why this matters",
                f"Why does reducing my reliance on {dominant.lower()} improve outfit options?",
            )

        if gap_type == WardrobeGapType.MISSING_CATEGORY.value and gap.category:
            category = gap.category.lower()
            if category in {"bottom", "bottoms", "trousers", "pants", "trouser"} and tops:
                top_names = ", ".join(item.name for item in tops[:2])
                return (
                    "Unlock your tops with one strong bottom",
                    f"A versatile navy trouser would unlock many combinations with {top_names}.",
                    "Build outfits with what I own",
                    "Build outfits with the tops I already own.",
                )
            return (
                f"Add depth in {category}",
                f"A considered {category} piece would make your existing wardrobe work harder.",
                "Show compatible outfits",
                f"Show me outfit ideas that need a stronger {category} foundation.",
            )

        if gap_type == WardrobeGapType.MISSING_SEASONAL.value:
            season_label = (gap.season or "transitional").replace("_", " ").title()
            return (
                f"Prepare for {season_label.lower()} dressing",
                f"One or two {season_label.lower()} pieces would keep your wardrobe feeling current.",
                "Show matching wardrobe items",
                f"Which of my current pieces work best for {season_label.lower()}?",
            )

        if gap_type == WardrobeGapType.MISSING_FORMAL_WEAR.value:
            return (
                "Add polish for formal moments",
                "One tailored blazer or refined trouser would elevate your office and evening options.",
                "Build outfits with what I own",
                "Build polished outfits with what I already own.",
            )

        if gap_type in {WardrobeGapType.MISSING_CASUAL_WEAR.value, "missing_casual_ware"}:
            return (
                "Make everyday dressing easier",
                "A relaxed knit or easy trouser would give you effortless off-duty options.",
                "Show compatible outfits",
                "Show me easy casual outfits from my wardrobe.",
            )

        if gap_type == WardrobeGapType.DUPLICATE_CATEGORY.value and gap.category:
            return (
                f"You have depth in {gap.category.lower()}",
                f"Invest in a contrasting category — your {gap.category.lower()} collection is already strong.",
                "Why this matters",
                f"Why should I diversify away from more {gap.category.lower()} pieces?",
            )

        if gap_type == WardrobeGapType.WARDROBE_BALANCE.value:
            return (
                "Strengthen your foundations",
                "A few versatile basics would make the rest of your wardrobe combine more intuitively.",
                "Show matching wardrobe items",
                "Show me the most versatile pieces already in my wardrobe.",
            )

        return (
            "Refine your wardrobe",
            gap.description.rstrip(".") + ".",
            "Why this matters",
            "Why does this recommendation matter for my wardrobe?",
        )

    @staticmethod
    def _gap_type_rank(gap_type: WardrobeGapType | str) -> int:
        normalized = _normalize_gap_type(gap_type)
        ordering = {
            WardrobeGapType.MISSING_CATEGORY.value: 6,
            WardrobeGapType.MISSING_FORMAL_WEAR.value: 5,
            WardrobeGapType.COLOR_IMBALANCE.value: 4,
            WardrobeGapType.MISSING_SEASONAL.value: 3,
            WardrobeGapType.WARDROBE_BALANCE.value: 2,
            WardrobeGapType.DUPLICATE_CATEGORY.value: 1,
            WardrobeGapType.MISSING_CASUAL_WEAR.value: 1,
        }
        return ordering.get(normalized, 0)

    @staticmethod
    def _all_items(context: WardrobeContext) -> list[WardrobeItemContext]:
        seen: set[str] = set()
        items: list[WardrobeItemContext] = []
        for collection in (
            context.wardrobe_items,
            context.favorite_items,
            context.recently_added,
        ):
            for item in collection:
                key = str(item.id)
                if key in seen:
                    continue
                seen.add(key)
                items.append(item)
        return items

    @staticmethod
    def _items_in_categories(
        items: list[WardrobeItemContext],
        tokens: tuple[str, ...],
    ) -> list[WardrobeItemContext]:
        matched: list[WardrobeItemContext] = []
        for item in items:
            category = item.category.lower()
            if any(token in category for token in tokens):
                matched.append(item)
        return matched

    @staticmethod
    def _dominant_colors(context: WardrobeContext) -> list[str]:
        if not context.color_distribution:
            return []
        ranked = sorted(context.color_distribution, key=lambda entry: entry.count, reverse=True)
        return [entry.color for entry in ranked if entry.color]

    @staticmethod
    def _is_neutral_heavy(colors: list[str]) -> bool:
        if not colors:
            return True
        normalized = [color.strip().lower() for color in colors[:3]]
        return all(color in _NEUTRAL_COLORS for color in normalized)

    @staticmethod
    def _palette_label(colors: list[str]) -> str:
        if not colors:
            return "neutral"
        if len(colors) == 1:
            return colors[0].lower()
        return f"{colors[0].lower()} and {colors[1].lower()}"

    @staticmethod
    def _suggested_accent_color(colors: list[str]) -> str:
        present = {color.strip().lower() for color in colors}
        for candidate in ("deep green", "burgundy", "camel", "soft pink", "cobalt"):
            if candidate.split()[-1] not in present and candidate not in present:
                return candidate
        return "deep green"

    @staticmethod
    def _owned_garment_index(context: WardrobeContext) -> list[tuple[str, str]]:
        index: list[tuple[str, str]] = []
        for item in WardrobeInsightCurator._all_items(context):
            index.append((item.category.lower(), item.name.lower()))
            if item.color:
                index.append((item.category.lower(), item.color.lower()))
        return index

    @staticmethod
    def _already_owned(
        recommendation: ShoppingRecommendation,
        owned: list[tuple[str, str]],
    ) -> bool:
        suggestion = recommendation.suggestion.strip().lower()
        category = (recommendation.category or "").strip().lower()
        if not suggestion:
            return False

        suggestion_tokens = {token for token in suggestion.replace("-", " ").split() if len(token) > 2}

        for item_category, token in owned:
            if not token:
                continue
            if suggestion == token or suggestion in token or token in suggestion:
                if WardrobeInsightCurator._categories_overlap(category, item_category):
                    return True
            name_tokens = {part for part in token.replace("-", " ").split() if len(part) > 2}
            if len(suggestion_tokens & name_tokens) >= 2 and WardrobeInsightCurator._categories_overlap(
                category,
                item_category,
            ):
                return True
        return False

    @staticmethod
    def _categories_overlap(requested: str, actual: str) -> bool:
        if not requested:
            return True
        if requested in actual or actual in requested:
            return True
        bottom_tokens = ("bottom", "trouser", "pant", "chino", "skirt", "jean")
        top_tokens = ("top", "shirt", "blouse", "tee", "knit", "sweater")
        shoe_tokens = ("shoe", "sneaker", "boot", "heel", "loafer", "flat")
        for group in (bottom_tokens, top_tokens, shoe_tokens):
            if any(token in requested for token in group) and any(token in actual for token in group):
                return True
        return False

    @staticmethod
    def _looks_generic(text: str) -> bool:
        lowered = text.lower()
        generic_markers = (
            "would make dressing",
            "would unlock many",
            "foundation piece",
            "consider adding",
            "shopping suggestions",
        )
        return any(marker in lowered for marker in generic_markers)
