"""Conservative preference signals from RecommendationEvent. Not ML.

Weights (added to item score, which already uses +3 occasion / +6 required):
- liked/saved color or subtype: +0.12 per evidence, capped +0.36
- disliked: -0.12 per evidence, capped -0.36
One event barely moves ranking. Hard constraints still run first and can zero the candidate.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.models.recommendation_event import RecommendationEvent


@dataclass(frozen=True)
class PreferenceSignal:
    dimension: str
    value: str
    direction: str
    confidence: float
    evidence_count: int
    last_seen: str | None = None
    context: str | None = None


def color_delta_from_profile(profile: object | None) -> dict[str, float]:
    """Map UserPreferenceProfile color signals into a small ranking delta."""
    if profile is None:
        return {}
    favorite = getattr(profile, "favorite_colors", None) or []
    disliked = getattr(profile, "disliked_colors", None) or []
    delta: dict[str, float] = {}
    for signal in favorite:
        value = str(getattr(signal, "value", "")).lower()
        count = int(getattr(signal, "evidence_count", 1) or 1)
        if value:
            delta[value] = delta.get(value, 0.0) + min(0.36, 0.12 * count)
    for signal in disliked:
        value = str(getattr(signal, "value", "")).lower()
        count = int(getattr(signal, "evidence_count", 1) or 1)
        if value:
            delta[value] = delta.get(value, 0.0) - min(0.36, 0.12 * count)
    return {key: max(-0.4, min(0.4, value)) for key, value in delta.items()}


def attribute_delta_from_profile(profile: object | None) -> dict[str, dict[str, float]]:
    """Small deterministic deltas for reliable non-color preference signals."""
    if profile is None:
        return {}

    def _signals(name: str) -> list[object]:
        value = getattr(profile, name, None)
        return list(value or [])

    deltas: dict[str, dict[str, float]] = {}

    def _add(dimension: str, raw: str, amount: float) -> None:
        value = raw.strip().lower().replace(" ", "_")
        if not value:
            return
        bucket = deltas.setdefault(dimension, {})
        bucket[value] = max(-0.25, min(0.25, bucket.get(value, 0.0) + amount))

    for signal in _signals("favorite_fabrics"):
        value = str(getattr(signal, "value", "") or "")
        count = int(getattr(signal, "evidence_count", 1) or 1)
        confidence = float(getattr(signal, "confidence", 0.0) or 0.0)
        if count >= 2 or confidence >= 0.7:
            amount = min(0.18, 0.06 * count)
            _add("material", value, amount)
            _add("texture", value, amount * 0.7)

    for signal in _signals("favorite_silhouettes"):
        value = str(getattr(signal, "value", "") or "")
        count = int(getattr(signal, "evidence_count", 1) or 1)
        confidence = float(getattr(signal, "confidence", 0.0) or 0.0)
        if count >= 2 or confidence >= 0.7:
            amount = min(0.18, 0.06 * count)
            _add("silhouette", value, amount)
            _add("fit", value, amount)

    for signal in _signals("preferred_style_profiles"):
        value = str(getattr(signal, "value", "") or "")
        count = int(getattr(signal, "evidence_count", 1) or 1)
        confidence = float(getattr(signal, "confidence", 0.0) or 0.0)
        if count >= 2 or confidence >= 0.7:
            _add("style", value, min(0.2, 0.05 * count))

    for signal in _signals("favorite_shoe_categories"):
        value = str(getattr(signal, "value", "") or "").rstrip("s")
        count = int(getattr(signal, "evidence_count", 1) or 1)
        confidence = float(getattr(signal, "confidence", 0.0) or 0.0)
        if count >= 2 or confidence >= 0.7:
            _add("subcategory", value, min(0.16, 0.05 * count))

    for signal in _signals("disliked_shoe_categories"):
        value = str(getattr(signal, "value", "") or "").rstrip("s")
        count = int(getattr(signal, "evidence_count", 1) or 1)
        confidence = float(getattr(signal, "confidence", 0.0) or 0.0)
        if count >= 2 or confidence >= 0.7:
            _add("subcategory", value, -min(0.22, 0.08 * count))

    return deltas


def signals_from_events(events: list[RecommendationEvent]) -> list[PreferenceSignal]:
    likes: Counter[str] = Counter()
    dislikes: Counter[str] = Counter()
    for event in events:
        context = event.context if isinstance(event.context, dict) else {}
        color = str(context.get("primary_color") or context.get("color") or "").lower()
        if not color:
            continue
        if event.event_type in {"OUTFIT_LIKED", "OUTFIT_SAVED"}:
            likes[color] += 1
        elif event.event_type == "OUTFIT_DISLIKED":
            dislikes[color] += 1
    signals: list[PreferenceSignal] = []
    for color, count in likes.items():
        signals.append(
            PreferenceSignal(
                dimension="color",
                value=color,
                direction="prefer",
                confidence=min(0.9, 0.2 * count),
                evidence_count=count,
            )
        )
    for color, count in dislikes.items():
        signals.append(
            PreferenceSignal(
                dimension="color",
                value=color,
                direction="avoid",
                confidence=min(0.9, 0.2 * count),
                evidence_count=count,
            )
        )
    return signals


def color_score_adjustment(color: str | None, signals: list[PreferenceSignal]) -> float:
    if not color:
        return 0.0
    normalized = color.lower()
    delta = 0.0
    for signal in signals:
        if signal.dimension != "color" or signal.value != normalized:
            continue
        step = 0.12 * signal.evidence_count
        if signal.direction == "prefer":
            delta += min(0.36, step)
        else:
            delta -= min(0.36, step)
    return delta
