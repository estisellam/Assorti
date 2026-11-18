"""Deterministic wardrobe intelligence analysis."""

from __future__ import annotations

from collections import Counter, defaultdict
from uuid import UUID

from app.ai.fashion_knowledge.loader import get_professional_knowledge_loader
from app.ai.intelligence.color_utils import is_neutral, normalize_color
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.wardrobe_index.schemas import WardrobeIndex
from app.ai.wardrobe_intelligence.schemas import (
    CategoryDistribution,
    ShoppingPriority,
    WardrobeAnalysis,
    WardrobeGap,
    WardrobeInsight,
)

_BUCKET_LABELS: dict[str, str] = {
    "top": "tops",
    "bottom": "bottoms",
    "dress": "dresses",
    "shoe": "shoes",
    "outer": "outerwear",
    "bag": "bags",
    "belt": "belts",
    "scarf": "scarves",
    "jewelry": "jewelry",
    "hat": "hats",
    "watch": "watches",
    "sunglasses": "sunglasses",
    "other": "other pieces",
}

_FORMAL_OCCASIONS = frozenset({"formal", "business", "office", "work", "professional"})
_CASUAL_OCCASIONS = frozenset({"casual", "weekend", "everyday", "relaxed"})
_EVENING_OCCASIONS = frozenset({"evening", "party", "cocktail", "dinner", "date", "night"})
_SUMMER_SEASONS = frozenset({"summer", "spring", "warm", "hot"})
_WINTER_SEASONS = frozenset({"winter", "cold", "autumn", "fall"})

_GARMENT_HINTS: dict[str, tuple[str, ...]] = {
    "blazer": ("blazer", "jacket"),
    "structured blazer": ("blazer", "structured"),
    "white button-down shirt": ("button", "shirt", "white"),
    "white shirt": ("shirt", "white"),
    "black loafers": ("loafer", "black"),
    "loafers": ("loafer",),
    "formal shoes": ("oxford", "heel", "pump", "loafer"),
    "neutral handbag": ("bag", "neutral"),
    "tailored trousers": ("trouser", "pant"),
    "sheath dress": ("sheath", "dress"),
    "waterproof outerwear": ("rain", "waterproof", "trench"),
}


class WardrobeIntelligenceService:
    """Analyze a complete wardrobe index without LLM reasoning."""

    _UNDERUSED_PAIR_THRESHOLD = 2
    _BALANCE_DOMINANCE_RATIO = 0.45

    def analyze(self, wardrobe_index: WardrobeIndex) -> WardrobeAnalysis:
        """Produce structured wardrobe intelligence from a complete index."""
        items = wardrobe_index.all_items()
        total = len(items)
        if total == 0:
            return WardrobeAnalysis(total_items=0)

        bucket_counts = wardrobe_index.bucket_counts()
        category_distribution = self._build_category_distribution(bucket_counts, total)
        color_insights = self._build_color_insights(items, total)
        season_insights = self._build_season_insights(items, total)
        occasion_insights = self._build_occasion_insights(items, total)
        balance_insights = self._build_balance_insights(items, bucket_counts, total)
        versatility_map = self._estimate_pair_counts(items)
        underused_opportunities = self._build_underused_opportunities(items, versatility_map)
        gaps = self._build_gaps(items, bucket_counts)
        shopping_priorities = self._build_shopping_priorities(
            items=items,
            bucket_counts=bucket_counts,
            gaps=gaps,
            versatility_map=versatility_map,
        )

        versatile_ids = [
            str(item_id)
            for item_id, pair_count in versatility_map.items()
            if pair_count >= max(4, total // 5)
        ]
        underused_ids = [
            str(item_id)
            for item_id, pair_count in versatility_map.items()
            if pair_count <= self._UNDERUSED_PAIR_THRESHOLD
        ]

        insights = [
            *color_insights,
            *season_insights,
            *occasion_insights,
            *balance_insights,
            *underused_opportunities,
        ]

        return WardrobeAnalysis(
            total_items=total,
            category_distribution=category_distribution,
            color_insights=color_insights,
            season_insights=season_insights,
            occasion_insights=occasion_insights,
            balance_insights=balance_insights,
            gaps=gaps,
            underused_opportunities=underused_opportunities,
            shopping_priorities=shopping_priorities,
            insights=insights,
            versatile_garment_ids=versatile_ids[:12],
            underused_garment_ids=underused_ids[:12],
        )

    def _build_category_distribution(
        self,
        bucket_counts: dict[str, int],
        total: int,
    ) -> list[CategoryDistribution]:
        distribution: list[CategoryDistribution] = []
        for bucket, count in sorted(bucket_counts.items(), key=lambda entry: entry[1], reverse=True):
            distribution.append(
                CategoryDistribution(
                    bucket=bucket,
                    label=_BUCKET_LABELS.get(bucket, bucket.replace("_", " ")),
                    count=count,
                    percentage=self._percent(count, total),
                )
            )
        return distribution

    def _build_color_insights(self, items: list[WardrobeItemContext], total: int) -> list[WardrobeInsight]:
        insights: list[WardrobeInsight] = []
        color_counts = Counter(
            normalize_color(item.color) or (item.color or "").lower()
            for item in items
            if item.color
        )
        if not color_counts:
            return insights

        colored_total = sum(color_counts.values())
        dominant_color, dominant_count = color_counts.most_common(1)[0]
        insights.append(
            WardrobeInsight(
                category="color",
                title="Dominant color",
                observation=f"{dominant_color.title()} represents {self._percent(dominant_count, colored_total):.0f}% of colour-tagged garments.",
                reasoning="Dominant colours shape the palette available for daily outfit combinations.",
            )
        )

        neutral_count = sum(count for color, count in color_counts.items() if is_neutral(color))
        if colored_total and neutral_count / colored_total >= 0.6:
            insights.append(
                WardrobeInsight(
                    category="color",
                    title="Neutral palette dominance",
                    observation="Neutral colours dominate the wardrobe.",
                    reasoning=f"{self._percent(neutral_count, colored_total):.0f}% of tagged pieces are neutral, supporting capsule combinations.",
                )
            )

        light_colors = sum(
            count
            for color, count in color_counts.items()
            if color in {"white", "cream", "beige", "ivory", "light", "pastel"}
        )
        if colored_total and light_colors / colored_total <= 0.12:
            insights.append(
                WardrobeInsight(
                    category="color",
                    title="Limited light colours",
                    observation="Very few light-coloured garments.",
                    reasoning="Light neutrals would increase contrast options without breaking a restrained palette.",
                )
            )
        return insights

    def _build_season_insights(self, items: list[WardrobeItemContext], total: int) -> list[WardrobeInsight]:
        insights: list[WardrobeInsight] = []
        season_counts = Counter()
        for item in items:
            seasons = self._item_seasons(item)
            for season in seasons:
                season_counts[season] += 1

        if not season_counts:
            return insights

        summer_count = sum(season_counts[season] for season in season_counts if season in _SUMMER_SEASONS)
        winter_count = sum(season_counts[season] for season in season_counts if season in _WINTER_SEASONS)
        tagged_total = sum(season_counts.values())

        if tagged_total:
            if summer_count / tagged_total >= 0.55:
                insights.append(
                    WardrobeInsight(
                        category="season",
                        title="Summer-weight wardrobe",
                        observation=f"{self._percent(summer_count, tagged_total):.0f}% of season-tagged garments read warm-weather.",
                        reasoning="The wardrobe is weighted toward summer dressing.",
                    )
                )
            if winter_count / tagged_total <= 0.15:
                insights.append(
                    WardrobeInsight(
                        category="season",
                        title="Limited winter coverage",
                        observation="Very limited winter wardrobe.",
                        reasoning="Cold-weather layers and outerwear are underrepresented.",
                    )
                )

        if not self._wardrobe_has_hint(items, _GARMENT_HINTS["waterproof outerwear"]):
            insights.append(
                WardrobeInsight(
                    category="season",
                    title="No waterproof outerwear",
                    observation="No waterproof outerwear detected.",
                    reasoning="Rain-ready outer layers would extend seasonal usability.",
                )
            )
        return insights

    def _build_occasion_insights(self, items: list[WardrobeItemContext], total: int) -> list[WardrobeInsight]:
        insights: list[WardrobeInsight] = []
        occasion_counts = Counter()
        for item in items:
            occasions = self._item_occasions(item)
            for occasion in occasions:
                occasion_counts[occasion] += 1

        formal = sum(count for occ, count in occasion_counts.items() if occ in _FORMAL_OCCASIONS)
        casual = sum(count for occ, count in occasion_counts.items() if occ in _CASUAL_OCCASIONS)
        evening = sum(count for occ, count in occasion_counts.items() if occ in _EVENING_OCCASIONS)
        tagged = sum(occasion_counts.values()) or total

        if casual >= formal * 2 and casual >= evening:
            insights.append(
                WardrobeInsight(
                    category="occasion",
                    title="Casual wardrobe strength",
                    observation="Strong casual wardrobe.",
                    reasoning=f"Casual-tagged pieces outnumber formal ({formal}) and evening ({evening}) options.",
                )
            )
        if formal <= max(1, total // 12):
            insights.append(
                WardrobeInsight(
                    category="occasion",
                    title="Limited formal clothing",
                    observation="Very limited formal clothing.",
                    reasoning="Business and formal dress codes have few dedicated garments.",
                )
            )
        if not self._has_business_attire(items):
            insights.append(
                WardrobeInsight(
                    category="occasion",
                    title="Missing business attire",
                    observation="No business attire core detected.",
                    reasoning="Blazers, tailored trousers, and closed-toe shoes are absent or sparse.",
                )
            )
        if evening <= max(1, total // 15):
            insights.append(
                WardrobeInsight(
                    category="occasion",
                    title="Missing evening wear",
                    observation="No dedicated evening wear detected.",
                    reasoning="Elevated dresses or refined separates are underrepresented.",
                )
            )
        return insights

    def _build_balance_insights(
        self,
        items: list[WardrobeItemContext],
        bucket_counts: dict[str, int],
        total: int,
    ) -> list[WardrobeInsight]:
        insights: list[WardrobeInsight] = []
        tops = [item for item in items if engine_bucket(item.category, item.name) == "top"]
        top_colors = Counter(
            normalize_color(item.color) or (item.color or "").lower()
            for item in tops
            if item.color
        )
        if top_colors:
            dominant_color, count = top_colors.most_common(1)[0]
            if count / max(1, len(tops)) >= self._BALANCE_DOMINANCE_RATIO:
                insights.append(
                    WardrobeInsight(
                        category="balance",
                        title="Top colour concentration",
                        observation=f"Too many {dominant_color} tops.",
                        reasoning=f"{count} of {len(tops)} tops share the same dominant colour.",
                    )
                )

        shoes = [item for item in items if engine_bucket(item.category, item.name) == "shoe"]
        shoe_names = Counter(item.name.lower() for item in shoes)
        if shoes and shoe_names:
            dominant_name, count = shoe_names.most_common(1)[0]
            if count >= 3 and "sneaker" in dominant_name:
                insights.append(
                    WardrobeInsight(
                        category="balance",
                        title="Similar footwear repetition",
                        observation="Too many similar sneakers.",
                        reasoning=f"{count} footwear pieces overlap in function and silhouette.",
                    )
                )

        outer_count = bucket_counts.get("outer", 0)
        top_count = bucket_counts.get("top", 0)
        if top_count >= 6 and outer_count <= 1:
            insights.append(
                WardrobeInsight(
                    category="balance",
                    title="Layering shortage",
                    observation="Too few layering garments.",
                    reasoning=f"{top_count} tops are supported by only {outer_count} outer layer(s).",
                )
            )

        accessory_count = sum(
            bucket_counts.get(bucket, 0)
            for bucket in ("bag", "belt", "scarf", "jewelry", "hat", "watch", "sunglasses")
        )
        if total >= 12 and accessory_count <= 2:
            insights.append(
                WardrobeInsight(
                    category="balance",
                    title="Accessory shortage",
                    observation="Too few accessories.",
                    reasoning="Accessories help complete outfits without adding core-garment redundancy.",
                )
            )
        return insights

    def _build_underused_opportunities(
        self,
        items: list[WardrobeItemContext],
        versatility_map: dict[UUID, int],
    ) -> list[WardrobeInsight]:
        insights: list[WardrobeInsight] = []
        for item in items:
            pair_count = versatility_map.get(item.id, 0)
            if pair_count > self._UNDERUSED_PAIR_THRESHOLD:
                continue
            bucket = engine_bucket(item.category, item.name)
            partner_label = self._partner_label(bucket)
            insights.append(
                WardrobeInsight(
                    category="underused",
                    title=f"Underused: {item.name}",
                    observation=f"{item.name} participates in very few outfit combinations.",
                    reasoning=f"This {bucket} has very few compatible {partner_label}.",
                )
            )
        return insights[:8]

    def _build_gaps(
        self,
        items: list[WardrobeItemContext],
        bucket_counts: dict[str, int],
    ) -> list[WardrobeGap]:
        gaps: list[WardrobeGap] = []
        loader = get_professional_knowledge_loader()
        dress_module = loader.get("dress_code")
        if dress_module is not None:
            for dress_code in dress_module.dress_codes:
                if dress_code.id not in {"business_professional", "smart_casual", "cocktail"}:
                    continue
                for garment_label in dress_code.acceptable_garments[:4]:
                    if self._wardrobe_has_label(items, garment_label):
                        continue
                    bucket = self._label_bucket(garment_label)
                    gaps.append(
                        WardrobeGap(
                            gap_id=f"{dress_code.id}:{garment_label.lower().replace(' ', '_')}",
                            label=garment_label,
                            bucket=bucket,
                            reason=f"Useful for {dress_code.name} outfits but not present in the wardrobe.",
                            source="dress_code",
                        )
                    )

        if bucket_counts.get("shoe", 0) <= 1:
            gaps.append(
                WardrobeGap(
                    gap_id="footwear:versatile_shoe",
                    label="Versatile neutral shoes",
                    bucket="shoe",
                    reason="Footwear options are too limited to complete existing top-and-bottom combinations.",
                    source="wardrobe_balance",
                )
            )
        if bucket_counts.get("outer", 0) == 0 and bucket_counts.get("top", 0) >= 3:
            gaps.append(
                WardrobeGap(
                    gap_id="layering:structured_blazer",
                    label="Structured blazer",
                    bucket="outer",
                    reason="Layering pieces are missing despite a strong top collection.",
                    source="wardrobe_balance",
                )
            )
        return self._dedupe_gaps(gaps)[:10]

    def _build_shopping_priorities(
        self,
        *,
        items: list[WardrobeItemContext],
        bucket_counts: dict[str, int],
        gaps: list[WardrobeGap],
        versatility_map: dict[UUID, int],
    ) -> list[ShoppingPriority]:
        priorities: list[ShoppingPriority] = []
        core_paths = bucket_counts.get("top", 0) * bucket_counts.get("bottom", 0)
        shoe_multiplier = max(1, bucket_counts.get("shoe", 0))

        if bucket_counts.get("outer", 0) == 0 and bucket_counts.get("top", 0) >= 3:
            priorities.append(
                ShoppingPriority(
                    rank=1,
                    label="Navy blazer",
                    explanation=(
                        "Adding a navy blazer would increase the number of business outfits "
                        f"and elevate {bucket_counts.get('top', 0)} existing tops."
                    ),
                    impact_score=8.5,
                    related_buckets=["outer", "top", "bottom"],
                )
            )

        if bucket_counts.get("shoe", 0) <= 1 and core_paths > 0:
            priorities.append(
                ShoppingPriority(
                    rank=len(priorities) + 1,
                    label="Black loafers",
                    explanation=(
                        "A pair of black loafers would complete many existing outfits "
                        f"across roughly {core_paths * shoe_multiplier} top-and-bottom paths."
                    ),
                    impact_score=8.0,
                    related_buckets=["shoe", "top", "bottom"],
                )
            )

        for gap in gaps[:4]:
            if any(priority.label.lower() in gap.label.lower() for priority in priorities):
                continue
            priorities.append(
                ShoppingPriority(
                    rank=len(priorities) + 1,
                    label=gap.label,
                    explanation=f"Adding {gap.label.lower()} would address a wardrobe gap: {gap.reason}",
                    impact_score=7.0,
                    related_buckets=[gap.bucket],
                )
            )

        if not priorities and versatility_map:
            weakest = min(versatility_map.values())
            if weakest <= 1:
                priorities.append(
                    ShoppingPriority(
                        rank=1,
                        label="Neutral layering piece",
                        explanation=(
                            "A versatile neutral layer would connect underused garments "
                            "and reduce reliance on one-off combinations."
                        ),
                        impact_score=6.5,
                        related_buckets=["outer", "top"],
                    )
                )

        for index, priority in enumerate(priorities, start=1):
            priority.rank = index
        return priorities[:5]

    def _estimate_pair_counts(self, items: list[WardrobeItemContext]) -> dict[UUID, int]:
        by_bucket: dict[str, list[WardrobeItemContext]] = defaultdict(list)
        for item in items:
            by_bucket[engine_bucket(item.category, item.name)].append(item)

        pair_counts: dict[UUID, int] = {}
        for item in items:
            bucket = engine_bucket(item.category, item.name)
            partners = self._compatible_partners(bucket, by_bucket)
            item_colors = {normalize_color(item.color) or (item.color or "").lower()}
            count = 0
            for partner in partners:
                partner_colors = {
                    normalize_color(partner.color) or (partner.color or "").lower()
                }
                if item_colors & partner_colors or any(
                    is_neutral(color) for color in item_colors | partner_colors
                ):
                    count += 1
            pair_counts[item.id] = count
        return pair_counts

    @staticmethod
    def _compatible_partners(
        bucket: str,
        by_bucket: dict[str, list[WardrobeItemContext]],
    ) -> list[WardrobeItemContext]:
        if bucket in {"top", "outer"}:
            return by_bucket.get("bottom", []) + by_bucket.get("dress", [])
        if bucket == "bottom":
            return by_bucket.get("top", []) + by_bucket.get("outer", [])
        if bucket == "dress":
            return by_bucket.get("shoe", []) + by_bucket.get("outer", [])
        if bucket == "shoe":
            return by_bucket.get("bottom", []) + by_bucket.get("dress", [])
        return []

    @staticmethod
    def _item_seasons(item: WardrobeItemContext) -> set[str]:
        seasons: set[str] = set()
        if item.season:
            seasons.add(item.season.strip().lower())
        metadata = item.fashion_metadata
        if metadata is not None:
            seasons.update(season.strip().lower() for season in metadata.suitable_seasons)
        return seasons

    @staticmethod
    def _item_occasions(item: WardrobeItemContext) -> set[str]:
        occasions: set[str] = set()
        if item.occasion:
            occasions.add(item.occasion.strip().lower())
        metadata = item.fashion_metadata
        if metadata is not None:
            occasions.update(occasion.strip().lower() for occasion in metadata.occasions)
        return occasions

    @staticmethod
    def _has_business_attire(items: list[WardrobeItemContext]) -> bool:
        has_blazer = any(
            "blazer" in f"{item.name} {item.category}".lower()
            for item in items
            if engine_bucket(item.category, item.name) in {"outer", "top"}
        )
        has_tailored_bottom = any(
            engine_bucket(item.category, item.name) == "bottom"
            and any(token in f"{item.name} {item.category}".lower() for token in ("trouser", "pant", "skirt"))
            for item in items
        )
        has_formal_shoe = any(
            engine_bucket(item.category, item.name) == "shoe"
            and any(token in item.name.lower() for token in ("loafer", "oxford", "heel", "pump"))
            for item in items
        )
        return has_blazer and has_tailored_bottom and has_formal_shoe

    @staticmethod
    def _wardrobe_has_label(items: list[WardrobeItemContext], label: str) -> bool:
        hints = _GARMENT_HINTS.get(label.lower(), (label.lower(),))
        return WardrobeIntelligenceService._wardrobe_has_hint(items, hints)

    @staticmethod
    def _wardrobe_has_hint(items: list[WardrobeItemContext], hints: tuple[str, ...]) -> bool:
        for item in items:
            haystack = f"{item.name} {item.category}".lower()
            if all(hint in haystack for hint in hints):
                return True
            if any(hint in haystack for hint in hints):
                return True
        return False

    @staticmethod
    def _label_bucket(label: str) -> str:
        lowered = label.lower()
        if any(token in lowered for token in ("shoe", "heel", "loafer", "sneaker", "boot")):
            return "shoe"
        if any(token in lowered for token in ("blazer", "jacket", "coat", "outer")):
            return "outer"
        if any(token in lowered for token in ("bag", "handbag")):
            return "bag"
        if "dress" in lowered:
            return "dress"
        if any(token in lowered for token in ("trouser", "pant", "skirt", "bottom")):
            return "bottom"
        if "shirt" in lowered or "blouse" in lowered or "top" in lowered:
            return "top"
        return "other"

    @staticmethod
    def _partner_label(bucket: str) -> str:
        mapping = {
            "top": "bottoms",
            "bottom": "tops",
            "dress": "shoes or layers",
            "shoe": "bottoms or dresses",
            "outer": "tops or bottoms",
        }
        return mapping.get(bucket, "pieces")

    @staticmethod
    def _dedupe_gaps(gaps: list[WardrobeGap]) -> list[WardrobeGap]:
        seen: set[str] = set()
        unique: list[WardrobeGap] = []
        for gap in gaps:
            key = gap.label.lower()
            if key in seen:
                continue
            seen.add(key)
            unique.append(gap)
        return unique

    @staticmethod
    def _percent(part: int, whole: int) -> float:
        if whole <= 0:
            return 0.0
        return round(part * 100.0 / whole, 1)
