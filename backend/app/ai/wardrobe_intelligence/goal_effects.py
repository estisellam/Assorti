"""Deterministic goal-oriented scoring helpers for evaluators."""

from __future__ import annotations

from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.wardrobe_intelligence.schemas import GoalProfile, WardrobeAnalysis, WardrobeGoalType

_NEUTRAL_COLORS = frozenset({"black", "navy", "white", "beige", "cream", "gray", "grey", "camel", "brown"})


def apply_goal_effects_to_versatility(
    *,
    candidate: OutfitCandidateBrief,
    goal_profile: GoalProfile | None,
    wardrobe_analysis: WardrobeAnalysis | None,
    base_score: float,
    principles: list[str],
    notes: list[str],
) -> tuple[float, list[str], list[str]]:
    """Adjust versatility scoring based on active wardrobe goals."""
    if goal_profile is None or not goal_profile.has_active_goals():
        return base_score, principles, notes

    colors = [
        str(item.get("color") or "").strip().lower()
        for item in candidate.items
        if item.get("color")
    ]
    item_ids = {str(item_id) for item_id in candidate.item_ids}
    score = base_score

    for goal in goal_profile.active_goals:
        if goal == WardrobeGoalType.BUILD_CAPSULE_WARDROBE:
            if colors and all(color in _NEUTRAL_COLORS for color in colors):
                score += 0.8
                principles.append("Capsule wardrobe goal")
                notes.append(
                    "This outfit supports your goal of building a capsule wardrobe with neutral, interchangeable pieces."
                )
            if len(set(colors)) <= 2:
                score += 0.4

        if goal == WardrobeGoalType.MINIMIZE_SHOPPING:
            reused = item_ids & set(wardrobe_analysis.versatile_garment_ids if wardrobe_analysis else [])
            if reused:
                score += 0.7
                principles.append("Maximize existing wardrobe reuse")
                notes.append(
                    "This recommendation avoids purchasing additional garments by reusing versatile wardrobe pieces."
                )

        if goal == WardrobeGoalType.TRAVEL_LIGHT:
            if len(candidate.items) <= 3:
                score += 0.6
                principles.append("Travel-light packing")
                notes.append(
                    "This outfit supports your travel-light goal with fewer pieces that combine broadly."
                )
            if _has_wrinkle_resistant_fabric(candidate):
                score += 0.3

    return score, principles, notes


def apply_goal_effects_to_personalization(
    *,
    candidate: OutfitCandidateBrief,
    goal_profile: GoalProfile | None,
    base_score: float,
    principles: list[str],
    notes: list[str],
) -> tuple[float, list[str], list[str]]:
    """Adjust personalization scoring based on active wardrobe goals."""
    if goal_profile is None or not goal_profile.has_active_goals():
        return base_score, principles, notes

    colors = [
        str(item.get("color") or "").strip().lower()
        for item in candidate.items
        if item.get("color")
    ]
    categories = [
        engine_bucket(str(item.get("category") or ""), str(item.get("name") or ""))
        for item in candidate.items
    ]
    score = base_score

    for goal in goal_profile.active_goals:
        if goal == WardrobeGoalType.DRESS_MORE_PROFESSIONALLY:
            if "outer" in categories or any("blazer" in str(item.get("name", "")).lower() for item in candidate.items):
                score += 0.9
                principles.append("Professional polish")
                notes.append(
                    "This outfit supports your goal of dressing more professionally with structured layering."
                )
            if any("loafer" in str(item.get("name", "")).lower() for item in candidate.items):
                score += 0.5

        if goal == WardrobeGoalType.LOOK_TALLER:
            if colors and len(set(colors)) <= 2:
                score += 0.8
                principles.append("Vertical line continuity")
                notes.append(
                    "This outfit supports your look-taller goal with a lower-contrast, elongated palette."
                )
            if "bottom" in categories and any(
                token in f"{item.get('name', '')} {item.get('category', '')}".lower()
                for item in candidate.items
                for token in ("high waist", "high-waist", "high rise", "high-rise")
            ):
                score += 0.5

    return score, principles, notes


def wardrobe_utility_notes(
    *,
    candidate: OutfitCandidateBrief,
    wardrobe_analysis: WardrobeAnalysis | None,
) -> list[str]:
    """Generate grounded wardrobe utility notes for explanations."""
    if wardrobe_analysis is None:
        return []

    notes: list[str] = []
    candidate_ids = {str(item_id) for item_id in candidate.item_ids}
    versatile_overlap = candidate_ids & set(wardrobe_analysis.versatile_garment_ids)
    if versatile_overlap:
        notes.append(
            "This outfit reuses high-versatility wardrobe pieces that combine with many existing items."
        )

    for item in candidate.items:
        bucket = engine_bucket(str(item.get("category") or ""), str(item.get("name") or ""))
        if bucket == "outer" and wardrobe_analysis.gaps:
            notes.append(
                "This blazer was selected because it increases wardrobe versatility and addresses a layering gap."
            )
            break

    for priority in wardrobe_analysis.shopping_priorities[:2]:
        if priority.label.lower() in " ".join(item.get("name", "") for item in candidate.items).lower():
            notes.append(priority.explanation)
            break

    return notes[:3]


def _has_wrinkle_resistant_fabric(candidate: OutfitCandidateBrief) -> bool:
    for item in candidate.items:
        material = str(item.get("material") or "").lower()
        if any(token in material for token in ("jersey", "knit", "wool", "ponte", "crepe")):
            return True
    return False
