"""Pure analytics helpers for wardrobe chart data."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class ChartSlice:
    """Single slice for a pie or bar chart."""

    label: str
    value: int


@dataclass(frozen=True)
class CompletenessSlice:
    """Completeness score for one wardrobe group."""

    label: str
    percentage: int


@dataclass(frozen=True)
class InsightCard:
    """Intelligent wardrobe insight card."""

    title: str
    observation: str


@dataclass(frozen=True)
class WardrobeAnalyticsSnapshot:
    """Chart-ready wardrobe analytics snapshot."""

    is_empty: bool
    wardrobe_distribution: tuple[ChartSlice, ...] = ()
    season_distribution: tuple[ChartSlice, ...] = ()
    favorite_distribution: tuple[ChartSlice, ...] = ()
    color_distribution: tuple[ChartSlice, ...] = ()
    wardrobe_growth: tuple[ChartSlice, ...] = ()
    outfit_history: tuple[ChartSlice, ...] = ()
    category_usage: tuple[ChartSlice, ...] = ()
    completeness: tuple[CompletenessSlice, ...] = ()
    insight_cards: tuple[InsightCard, ...] = ()


def build_wardrobe_analytics_snapshot(
    *,
    clothing_items: list[dict[str, Any]],
    outfits: list[dict[str, Any]],
    analytics_payload: dict[str, Any] | None = None,
) -> WardrobeAnalyticsSnapshot:
    """Build chart datasets from wardrobe API payloads."""
    if not clothing_items and not outfits and not analytics_payload:
        return WardrobeAnalyticsSnapshot(is_empty=True)

    favorite_count = sum(1 for item in clothing_items if item.get("is_favorite"))
    non_favorite_count = max(len(clothing_items) - favorite_count, 0)

    wardrobe_distribution = _chart_slices_from_payload(
        analytics_payload,
        key="wardrobe_distribution",
        fallback=_empty_distribution(),
    )
    season_distribution = _chart_slices_from_payload(
        analytics_payload,
        key="season_distribution",
        fallback=_season_fallback(clothing_items),
    )
    color_distribution = _chart_slices_from_payload(
        analytics_payload,
        key="color_distribution",
        fallback=_color_fallback(clothing_items),
    )
    completeness = _completeness_from_payload(analytics_payload)
    insight_cards = _insights_from_payload(analytics_payload)
    outfit_history = _outfit_history_from_payload(analytics_payload, outfits)
    category_usage = _chart_slices_from_payload(
        analytics_payload,
        key="category_usage",
        fallback=(),
    )

    return WardrobeAnalyticsSnapshot(
        is_empty=len(clothing_items) == 0 and len(outfits) == 0,
        wardrobe_distribution=wardrobe_distribution,
        season_distribution=season_distribution,
        favorite_distribution=(
            ChartSlice("Favorite", favorite_count),
            ChartSlice("Regular", non_favorite_count),
        ),
        color_distribution=color_distribution,
        wardrobe_growth=_growth_timeline(clothing_items),
        outfit_history=outfit_history,
        category_usage=category_usage,
        completeness=completeness,
        insight_cards=insight_cards,
    )


def _chart_slices_from_payload(
    payload: dict[str, Any] | None,
    *,
    key: str,
    fallback: tuple[ChartSlice, ...],
) -> tuple[ChartSlice, ...]:
    if not payload:
        return fallback
    rows = payload.get(key) or []
    if not isinstance(rows, list) or not rows:
        return fallback
    slices = tuple(
        ChartSlice(label=str(row.get("label") or "Unknown"), value=int(row.get("value") or 0))
        for row in rows
    )
    return slices if any(slice_.value > 0 for slice_ in slices) else fallback


def _completeness_from_payload(payload: dict[str, Any] | None) -> tuple[CompletenessSlice, ...]:
    if not payload:
        return ()
    rows = payload.get("completeness") or []
    if not isinstance(rows, list):
        return ()
    return tuple(
        CompletenessSlice(
            label=str(row.get("label") or "Category"),
            percentage=max(0, min(100, int(row.get("percentage") or 0))),
        )
        for row in rows
    )


def _insights_from_payload(payload: dict[str, Any] | None) -> tuple[InsightCard, ...]:
    if not payload:
        return ()
    cards = payload.get("insight_cards") or []
    if not isinstance(cards, list):
        return ()
    insights: list[InsightCard] = []
    for card in cards[:4]:
        insights.append(
            InsightCard(
                title=str(card.get("title") or "Insight"),
                observation=str(card.get("observation") or ""),
            )
        )
    return tuple(insights)


def _outfit_history_from_payload(
    payload: dict[str, Any] | None,
    outfits: list[dict[str, Any]],
) -> tuple[ChartSlice, ...]:
    summary = (payload or {}).get("outfit_summary") or {}
    if isinstance(summary, dict) and any(summary.values()):
        return (
            ChartSlice("Generated", int(summary.get("generated") or 0)),
            ChartSlice("Saved", int(summary.get("saved") or 0)),
            ChartSlice("Favorite", int(summary.get("favorite") or 0)),
        )
    return (
        ChartSlice("Saved", len(outfits)),
        ChartSlice("Favorite", sum(1 for outfit in outfits if outfit.get("is_favorite"))),
        ChartSlice(
            "Generated",
            sum(1 for outfit in outfits if outfit.get("generated_by")),
        ),
    )


def _empty_distribution() -> tuple[ChartSlice, ...]:
    return (
        ChartSlice("Tops", 0),
        ChartSlice("Bottoms", 0),
        ChartSlice("Dresses", 0),
        ChartSlice("Shoes", 0),
        ChartSlice("Outerwear", 0),
        ChartSlice("Accessories", 0),
    )


def _season_fallback(clothing_items: list[dict[str, Any]]) -> tuple[ChartSlice, ...]:
    counts: Counter[str] = Counter()
    for item in clothing_items:
        season = _normalize_season(str(item.get("season") or ""))
        if season:
            counts[season] += 1
    if not counts:
        return (ChartSlice("No season data", 0),)
    return tuple(ChartSlice(label=label, value=value) for label, value in counts.most_common())


def _color_fallback(clothing_items: list[dict[str, Any]]) -> tuple[ChartSlice, ...]:
    counts: Counter[str] = Counter()
    for item in clothing_items:
        color = str(item.get("color") or "").strip()
        if color:
            counts[color.title()] += 1
    if not counts:
        return (ChartSlice("No colors yet", 0),)
    return tuple(
        ChartSlice(label=label, value=value)
        for label, value in counts.most_common(10)
    )


def _growth_timeline(clothing_items: list[dict[str, Any]]) -> tuple[ChartSlice, ...]:
    counts: Counter[str] = Counter()
    for item in clothing_items:
        month_key = _month_bucket(item.get("created_at"))
        if month_key:
            counts[month_key] += 1
    if not counts:
        return (ChartSlice("No history yet", 0),)
    ordered = sorted(counts.items(), key=lambda entry: entry[0])[-12:]
    return tuple(
        ChartSlice(label=_format_month(label), value=value)
        for label, value in ordered
    )


def _normalize_season(raw: str) -> str:
    season = raw.strip().lower()
    if not season:
        return ""
    if season in {"fall", "autumn"}:
        return "Autumn"
    if season in {"all", "all season", "all-season", "year-round"}:
        return "All Season"
    return season.title()


def _month_bucket(raw_value: object) -> str | None:
    if raw_value is None:
        return None
    raw = str(raw_value).strip()
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.strftime("%Y-%m")


def _format_month(month_key: str) -> str:
    try:
        parsed = datetime.strptime(month_key, "%Y-%m")
    except ValueError:
        return month_key
    return parsed.strftime("%b %Y")
