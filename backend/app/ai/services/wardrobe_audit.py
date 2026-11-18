"""Data-driven professional wardrobe audit from owned garments."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from app.ai.intelligence.color_utils import is_colorful_garment, is_neutral, normalize_color
from app.ai.intelligence.inference import is_statement_candidate
from app.ai.recommendation.outfit_validator import category_bucket
from app.ai.schemas.recommendation_constants import RecommendationPriority, WardrobeGapType
from app.ai.schemas.structured_response import ShoppingRecommendation, WardrobeGapEntry
from app.ai.schemas.wardrobe_context import WardrobeContext, WardrobeItemContext

_FORMAL_OCCASIONS = frozenset({"formal", "business", "office", "work", "professional"})
_CASUAL_OCCASIONS = frozenset({"casual", "weekend", "everyday", "relaxed"})
_EVENING_OCCASIONS = frozenset({"evening", "party", "cocktail", "dinner", "date", "night"})


@dataclass(frozen=True)
class RankedWardrobeInsight:
    """One prioritized, data-backed wardrobe insight."""

    rank: int
    title: str
    observation: str
    reasoning: str
    impact: RecommendationPriority
    category: str | None = None


@dataclass(frozen=True)
class WardrobeAuditReport:
    """Structured wardrobe audit derived entirely from owned items."""

    total_items: int
    observations: tuple[str, ...]
    color_analysis: tuple[str, ...]
    balance_analysis: tuple[str, ...]
    outfit_potential: tuple[str, ...]
    ranked_insights: tuple[RankedWardrobeInsight, ...]
    shopping_recommendations: tuple[ShoppingRecommendation, ...]
    capsule_summary: tuple[str, ...] = ()
    dominant_colors: tuple[str, ...] = ()
    missing_neutrals: tuple[str, ...] = ()
    anchor_items: tuple[str, ...] = ()


@dataclass
class _VersatilityEntry:
    item: WardrobeItemContext
    pair_count: int


class WardrobeAuditService:
    """Build a luxury-stylist wardrobe audit backed by wardrobe statistics."""

    def build_report(
        self,
        context: WardrobeContext,
        *,
        capsule_requested: bool = False,
    ) -> WardrobeAuditReport:
        items = self._all_items(context)
        if not items:
            return WardrobeAuditReport(
                total_items=0,
                observations=("Your wardrobe has no catalogued pieces yet.",),
                color_analysis=(),
                balance_analysis=(),
                outfit_potential=(),
                ranked_insights=(),
                shopping_recommendations=(),
            )

        bucket_counts = Counter(category_bucket(item.category, item.name) for item in items)
        color_by_bucket = self._color_counts_by_bucket(items)
        observations = self._build_observations(items, bucket_counts, color_by_bucket)
        color_analysis = self._build_color_analysis(items, color_by_bucket)
        balance_analysis = self._build_balance_analysis(items, bucket_counts)
        versatility = self._estimate_versatility(items)
        outfit_potential = self._build_outfit_potential(versatility, bucket_counts)
        shopping = self._build_shopping_recommendations(items, bucket_counts, versatility)
        ranked = self._rank_insights(observations, balance_analysis, color_analysis, shopping)
        capsule = self._build_capsule_summary(items, versatility) if capsule_requested else ()

        dominant = tuple(
            color
            for color, _ in Counter(
                normalize_color(item.color) or (item.color or "").lower()
                for item in items
                if item.color
            ).most_common(5)
        )
        missing_neutrals = self._missing_neutrals(items)
        anchors = tuple(entry.item.name for entry in versatility[:5])

        return WardrobeAuditReport(
            total_items=len(items),
            observations=tuple(observations),
            color_analysis=tuple(color_analysis),
            balance_analysis=tuple(balance_analysis),
            outfit_potential=tuple(outfit_potential),
            ranked_insights=tuple(ranked),
            shopping_recommendations=tuple(shopping),
            capsule_summary=tuple(capsule),
            dominant_colors=dominant,
            missing_neutrals=missing_neutrals,
            anchor_items=anchors,
        )

    def to_gap_entries(self, report: WardrobeAuditReport) -> list[WardrobeGapEntry]:
        """Convert ranked audit insights into structured gap cards."""
        entries: list[WardrobeGapEntry] = []
        for insight in report.ranked_insights[:5]:
            entries.append(
                WardrobeGapEntry(
                    gap_type=WardrobeGapType.WARDROBE_BALANCE,
                    category=insight.category,
                    description=insight.observation,
                    title=insight.title,
                    severity=insight.impact,
                )
            )
        return entries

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

    def _color_counts_by_bucket(
        self,
        items: list[WardrobeItemContext],
    ) -> dict[str, Counter[str]]:
        counts: dict[str, Counter[str]] = defaultdict(Counter)
        for item in items:
            bucket = category_bucket(item.category, item.name)
            color = normalize_color(item.color) or (item.color or "unknown").lower()
            counts[bucket][color] += 1
        return counts

    def _build_observations(
        self,
        items: list[WardrobeItemContext],
        bucket_counts: Counter[str],
        color_by_bucket: dict[str, Counter[str]],
    ) -> list[str]:
        observations: list[str] = []
        top_colors = color_by_bucket.get("top", Counter())
        if top_colors:
            dominant = top_colors.most_common(1)[0]
            total_tops = sum(top_colors.values())
            observations.append(
                f"You own {dominant[1]} {dominant[0]} tops, representing "
                f"{self._percent(dominant[1], total_tops)} of your upper-body wardrobe."
            )
            if len(top_colors) > 1:
                runner_up = top_colors.most_common(2)[1]
                observations.append(
                    f"By contrast, you have only {runner_up[1]} {runner_up[0]} top(s)."
                )

        bottom_colors = color_by_bucket.get("bottom", Counter())
        if bottom_colors:
            dominant = bottom_colors.most_common(1)[0]
            if dominant[1] >= 3:
                observations.append(
                    f"Most of your bottoms are {dominant[0]}, giving you strong everyday versatility."
                )

        dresses = [item for item in items if category_bucket(item.category, item.name) == "dress"]
        statement_dresses = [
            item
            for item in dresses
            if is_statement_candidate(
                name=item.name,
                category=item.category,
                color=item.color or "",
            )
        ]
        layering = [
            item
            for item in items
            if category_bucket(item.category, item.name) in {"top", "outer"}
            and not is_statement_candidate(
                name=item.name,
                category=item.category,
                color=item.color or "",
            )
        ]
        if statement_dresses and len(layering) <= max(2, len(statement_dresses) // 2):
            observations.append(
                f"You have {len(statement_dresses)} statement dress(es) but only "
                f"{len(layering)} everyday layering piece(s)."
            )

        if bucket_counts.get("shoe", 0) == 0:
            observations.append("Your wardrobe catalogue includes no footwear yet.")
        elif bucket_counts.get("shoe", 0) == 1:
            observations.append("You rely on a single footwear option across most looks.")

        return observations

    def _build_color_analysis(
        self,
        items: list[WardrobeItemContext],
        color_by_bucket: dict[str, Counter[str]],
    ) -> list[str]:
        lines: list[str] = []
        all_colors = Counter(
            normalize_color(item.color) or (item.color or "").lower()
            for item in items
            if item.color
        )
        if not all_colors:
            return lines

        total = sum(all_colors.values())
        top_three = all_colors.most_common(3)
        palette = ", ".join(f"{color} ({count})" for color, count in top_three)
        lines.append(f"Dominant palette: {palette} across {total} colour-tagged pieces.")

        neutral_count = sum(count for color, count in all_colors.items() if is_neutral(color))
        accent_count = sum(count for color, count in all_colors.items() if is_colorful_garment(color))
        if total and neutral_count / total >= 0.65:
            lines.append(
                f"Your wardrobe is {self._percent(neutral_count, total)} neutral, "
                "which supports quiet-luxury combinations but limits contrast."
            )
        if accent_count <= max(1, total // 10):
            lines.append(
                "Accent colours are scarce — one or two intentional accents would multiply outfit options."
            )

        missing = self._missing_neutrals(items)
        if missing:
            lines.append(
                f"Missing neutrals: {', '.join(missing)}. These would bridge your existing pieces more easily."
            )

        top_whites = color_by_bucket.get("top", Counter()).get("white", 0)
        if top_whites >= 3:
            lines.append(
                f"With {top_whites} white tops, soft blue or olive bottoms would add depth "
                "without breaking a minimalist line."
            )
        return lines

    def _build_balance_analysis(
        self,
        items: list[WardrobeItemContext],
        bucket_counts: Counter[str],
    ) -> list[str]:
        lines: list[str] = []
        total = len(items)
        for bucket, label in (
            ("top", "tops"),
            ("bottom", "bottoms"),
            ("dress", "dresses"),
            ("outer", "outerwear"),
            ("shoe", "shoes"),
        ):
            count = bucket_counts.get(bucket, 0)
            if count:
                lines.append(f"{label.title()}: {count} ({self._percent(count, total)} of wardrobe).")

        occasion_counts = Counter(
            (item.occasion or "unspecified").strip().lower()
            for item in items
            if item.occasion
        )
        formal = sum(count for occ, count in occasion_counts.items() if occ in _FORMAL_OCCASIONS)
        casual = sum(count for occ, count in occasion_counts.items() if occ in _CASUAL_OCCASIONS)
        evening = sum(count for occ, count in occasion_counts.items() if occ in _EVENING_OCCASIONS)
        if formal or casual or evening:
            lines.append(
                f"Occasion mix — business/work: {formal}, casual: {casual}, evening: {evening}."
            )

        textures = Counter(
            (item.fashion_metadata.texture or item.fashion_metadata.material or "").lower()
            for item in items
            if item.fashion_metadata and (item.fashion_metadata.texture or item.fashion_metadata.material)
        )
        if textures:
            common = textures.most_common(2)
            lines.append(
                "Texture note: "
                + ", ".join(f"{name} ({count})" for name, count in common)
                + "."
            )
        return lines

    def _estimate_versatility(self, items: list[WardrobeItemContext]) -> list[_VersatilityEntry]:
        by_bucket: dict[str, list[WardrobeItemContext]] = defaultdict(list)
        for item in items:
            by_bucket[category_bucket(item.category, item.name)].append(item)

        entries: list[_VersatilityEntry] = []
        for item in items:
            bucket = category_bucket(item.category, item.name)
            if bucket in {"top", "outer"}:
                partners = by_bucket.get("bottom", []) + by_bucket.get("dress", [])
            elif bucket == "bottom":
                partners = by_bucket.get("top", []) + by_bucket.get("outer", [])
            elif bucket == "dress":
                partners = by_bucket.get("shoe", []) + by_bucket.get("outer", [])
            elif bucket == "shoe":
                partners = by_bucket.get("bottom", []) + by_bucket.get("dress", [])
            else:
                partners = [other for other in items if other.id != item.id]

            pair_count = 0
            item_colors = {normalize_color(item.color) or (item.color or "").lower()}
            for partner in partners:
                partner_colors = {
                    normalize_color(partner.color) or (partner.color or "").lower()
                }
                if item_colors & partner_colors or any(
                    is_neutral(color) for color in item_colors | partner_colors
                ):
                    pair_count += 1
            entries.append(_VersatilityEntry(item=item, pair_count=pair_count))

        entries.sort(key=lambda entry: entry.pair_count, reverse=True)
        return entries

    def _build_outfit_potential(
        self,
        versatility: list[_VersatilityEntry],
        bucket_counts: Counter[str],
    ) -> list[str]:
        if not versatility:
            return []
        lines: list[str] = []
        best = versatility[0]
        lines.append(
            f"Most versatile: {best.item.name} — pairs naturally with {best.pair_count} existing pieces."
        )
        weak = [entry for entry in versatility if entry.pair_count <= 1][:3]
        for entry in weak:
            lines.append(
                f"Harder to style: {entry.item.name} — limited natural pairings in the current wardrobe."
            )
        core_combos = bucket_counts.get("top", 0) * bucket_counts.get("bottom", 0)
        if core_combos:
            shoe_multiplier = max(1, bucket_counts.get("shoe", 0))
            lines.append(
                f"Estimated core outfit combinations: about {core_combos * shoe_multiplier} top/bottom/shoe paths."
            )
        return lines

    def _build_shopping_recommendations(
        self,
        items: list[WardrobeItemContext],
        bucket_counts: Counter[str],
        versatility: list[_VersatilityEntry],
    ) -> list[ShoppingRecommendation]:
        recommendations: list[ShoppingRecommendation] = []

        if bucket_counts.get("shoe", 0) <= 1:
            unlock = max(1, bucket_counts.get("top", 0) * bucket_counts.get("bottom", 0))
            recommendations.append(
                ShoppingRecommendation(
                    suggestion="Neutral loafers or elegant flats",
                    reasoning=(
                        f"You have {bucket_counts.get('top', 0)} tops and "
                        f"{bucket_counts.get('bottom', 0)} bottoms but only "
                        f"{bucket_counts.get('shoe', 0)} shoe option(s). "
                        f"A versatile neutral shoe could unlock roughly {unlock} additional combinations."
                    ),
                    category="shoes",
                    priority=RecommendationPriority.HIGH,
                    generated_from=["wardrobe_audit"],
                )
            )

        if bucket_counts.get("outer", 0) == 0 and bucket_counts.get("top", 0) >= 3:
            recommendations.append(
                ShoppingRecommendation(
                    suggestion="Lightweight structured blazer",
                    reasoning=(
                        f"With {bucket_counts.get('top', 0)} tops and no outerwear, "
                        "one blazer would elevate both work and evening separates."
                    ),
                    category="outerwear",
                    priority=RecommendationPriority.MEDIUM,
                    generated_from=["wardrobe_audit"],
                )
            )

        missing_neutrals = self._missing_neutrals(items)
        if missing_neutrals and bucket_counts.get("bottom", 0) <= 2:
            recommendations.append(
                ShoppingRecommendation(
                    suggestion=f"{missing_neutrals[0].title()} trousers or skirt",
                    reasoning=(
                        f"Your wardrobe lacks {missing_neutrals[0]} in bottoms. "
                        "Adding one would connect multiple existing tops."
                    ),
                    category="bottoms",
                    priority=RecommendationPriority.MEDIUM,
                    generated_from=["wardrobe_audit"],
                )
            )

        if versatility and versatility[-1].pair_count == 0:
            orphan = versatility[-1].item.name
            recommendations.append(
                ShoppingRecommendation(
                    suggestion="A complementary neutral basic",
                    reasoning=(
                        f"{orphan} currently has no natural pairings — "
                        "a neutral basic nearby would integrate it into daily rotation."
                    ),
                    priority=RecommendationPriority.LOW,
                    generated_from=["wardrobe_audit"],
                )
            )

        recommendations.sort(
            key=lambda entry: {
                RecommendationPriority.HIGH: 3,
                RecommendationPriority.MEDIUM: 2,
                RecommendationPriority.LOW: 1,
            }.get(entry.priority or RecommendationPriority.MEDIUM, 1),
            reverse=True,
        )
        return recommendations[:5]

    def _build_capsule_summary(
        self,
        items: list[WardrobeItemContext],
        versatility: list[_VersatilityEntry],
    ) -> list[str]:
        essentials = [entry.item.name for entry in versatility[:6] if entry.pair_count >= 2]
        redundant = [
            item.name
            for item in items
            if category_bucket(item.category, item.name) == "top"
            and sum(
                1
                for other in items
                if other.id != item.id
                and other.color == item.color
                and category_bucket(other.category, other.name) == "top"
            )
            >= 2
        ][:3]
        lines = [
            "Core essentials already owned: "
            + (", ".join(essentials) if essentials else "still building foundations")
            + ".",
        ]
        if redundant:
            lines.append(
                f"Potential redundancy: {', '.join(redundant)} overlap in colour and role."
            )
        low_use = [entry.item.name for entry in versatility if entry.pair_count <= 1][:3]
        if low_use:
            lines.append(
                f"Lower-combination pieces: {', '.join(low_use)} — consider styling around or editing later."
            )
        return lines

    def _rank_insights(
        self,
        observations: list[str],
        balance: list[str],
        color_lines: list[str],
        shopping: list[ShoppingRecommendation],
    ) -> list[RankedWardrobeInsight]:
        ranked: list[RankedWardrobeInsight] = []
        rank = 1
        for recommendation in shopping[:3]:
            ranked.append(
                RankedWardrobeInsight(
                    rank=rank,
                    title=recommendation.suggestion,
                    observation=recommendation.reasoning,
                    reasoning=recommendation.reasoning,
                    impact=recommendation.priority or RecommendationPriority.MEDIUM,
                    category=recommendation.category,
                )
            )
            rank += 1
        for line in (observations + color_lines + balance)[:4]:
            ranked.append(
                RankedWardrobeInsight(
                    rank=rank,
                    title="Wardrobe observation",
                    observation=line,
                    reasoning=line,
                    impact=RecommendationPriority.MEDIUM,
                )
            )
            rank += 1
        return ranked

    @staticmethod
    def _missing_neutrals(items: list[WardrobeItemContext]) -> tuple[str, ...]:
        present = {
            normalize_color(item.color) or (item.color or "").lower()
            for item in items
            if item.color
        }
        wanted = ("navy", "beige", "cream", "grey", "black", "white")
        return tuple(color for color in wanted if color not in present)

    @staticmethod
    def _percent(part: int, whole: int) -> str:
        if whole <= 0:
            return "0%"
        return f"{round(part / whole * 100)}%"
