"""Read-side wardrobe dashboard analytics builders."""

from __future__ import annotations

from collections import Counter

from app.ai.recommendation.engine_buckets import ACCESSORY_BUCKETS
from app.schemas.wardrobe_analytics import AnalyticsCount, CompletenessRow

_COMPLETENESS_GROUPS: tuple[tuple[str, str, frozenset[str], int], ...] = (
    ("Tops", "top", frozenset({"top"}), 8),
    ("Bottoms", "bottom", frozenset({"bottom"}), 6),
    ("Dresses", "dress", frozenset({"dress"}), 4),
    ("Shoes", "shoe", frozenset({"shoe"}), 5),
    ("Outerwear", "outer", frozenset({"outer"}), 3),
    ("Accessories", "accessories", ACCESSORY_BUCKETS | frozenset({"other"}), 5),
)

_WARDROBE_BUCKETS: tuple[tuple[str, frozenset[str]], ...] = (
    ("Tops", frozenset({"top"})),
    ("Bottoms", frozenset({"bottom"})),
    ("Dresses", frozenset({"dress"})),
    ("Shoes", frozenset({"shoe"})),
    ("Outerwear", frozenset({"outer"})),
    ("Accessories", ACCESSORY_BUCKETS | frozenset({"other"})),
)

_SEASON_ORDER = ("Spring", "Summer", "Autumn", "Winter", "All Season")


def wardrobe_distribution(bucket_counts: dict[str, int]) -> list[AnalyticsCount]:
    """Group engine bucket counts into dashboard wardrobe distribution rows."""
    rows: list[AnalyticsCount] = []
    for label, buckets in _WARDROBE_BUCKETS:
        value = sum(bucket_counts.get(bucket, 0) for bucket in buckets)
        rows.append(AnalyticsCount(label=label, value=value))
    return rows


def season_distribution(records: list[object]) -> list[AnalyticsCount]:
    """Normalize season counts for dashboard charts."""
    normalized: Counter[str] = Counter()
    for record in records:
        season = str(getattr(record, "season", "") or "").strip().lower()
        if not season:
            continue
        if season in {"fall", "autumn"}:
            normalized["Autumn"] += int(getattr(record, "count", 0))
        elif season in {"all", "all season", "all-season", "year-round"}:
            normalized["All Season"] += int(getattr(record, "count", 0))
        else:
            normalized[season.title()] += int(getattr(record, "count", 0))

    rows = [AnalyticsCount(label=label, value=normalized.get(label, 0)) for label in _SEASON_ORDER]
    return [row for row in rows if row.value > 0] or [AnalyticsCount(label="No season data", value=0)]


def completeness_rows(bucket_counts: dict[str, int]) -> list[CompletenessRow]:
    """Build wardrobe completeness scores from bucket counts."""
    rows: list[CompletenessRow] = []
    for label, _, buckets, target in _COMPLETENESS_GROUPS:
        count = sum(bucket_counts.get(bucket, 0) for bucket in buckets)
        percentage = 0 if target <= 0 else min(100, int(round(count / target * 100)))
        rows.append(CompletenessRow(label=label, percentage=percentage))
    return rows


def category_usage_from_outfits(outfits: list[object]) -> list[AnalyticsCount]:
    """Count category appearances across saved outfits."""
    usage: Counter[str] = Counter()
    for outfit in outfits:
        for link in getattr(outfit, "outfit_items", ()) or ():
            clothing_item = getattr(link, "clothing_item", None)
            if clothing_item is None or clothing_item.category is None:
                continue
            usage[str(clothing_item.category.name)] += 1
    if not usage:
        return []
    ranked = usage.most_common(8)
    return [AnalyticsCount(label=label, value=count) for label, count in ranked]
