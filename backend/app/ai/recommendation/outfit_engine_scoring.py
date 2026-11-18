"""Outfit engine candidate score normalization."""

from __future__ import annotations

# `score_item()` starts at 1.0 and stacks occasion, season, style, formality,
# footwear, and preference bonuses. Strong single items can reach ~12-14; the
# outfit engine averages item scores across the combination. This ceiling maps
# that raw average into a normalized rank score intended for the range [0, 1].
OUTFIT_ENGINE_RAW_SCORE_CEILING: float = 18.0
OUTFIT_ENGINE_RAW_SCORE_FLOOR: float = 0.05


def normalize_outfit_engine_score(raw_average: float, *, penalty: float = 0.0) -> float:
    """Map the average raw item score to a normalized outfit rank in [0, 1].

    The ceiling is a scaling divisor, not a hard cap on additive bonuses
    (occasion, must_include, color, personalization, diversity). Clamp here
    so every consumer sees a unit-interval rank.
    """
    adjusted = max(0.0, raw_average - penalty)
    normalized = adjusted / OUTFIT_ENGINE_RAW_SCORE_CEILING
    return round(max(OUTFIT_ENGINE_RAW_SCORE_FLOOR, min(1.0, normalized)), 3)
