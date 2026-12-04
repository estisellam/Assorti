"""Personal Brain: structured preference context for the Fashion Brain. No PII."""

from __future__ import annotations

from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile
from app.ai.providers.fashion import FashionPersonalContext


def taste_for_prompt(profile: UserPreferenceProfile | None) -> dict[str, list[str] | str] | None:
    """Short taste summary for Adèle. Colors and styles only — no ids, no raw chat."""
    if profile is None or not profile.has_signals():
        return None
    taste: dict[str, list[str] | str] = {}
    colors = profile.flatten_favorite_colors()[:5]
    if colors:
        taste["colors"] = colors
    avoid_colors = profile.flatten_disliked_colors()[:5]
    if avoid_colors:
        taste["avoid_colors"] = avoid_colors
    styles = profile.flatten_preferred_styles()[:4]
    if styles:
        taste["styles"] = styles
    shoes = PreferenceSignal.top_confidence_values(profile.favorite_shoe_categories, limit=3)
    if shoes:
        taste["shoes"] = shoes
    avoid_shoes = PreferenceSignal.top_confidence_values(profile.disliked_shoe_categories, limit=3)
    if avoid_shoes:
        taste["avoid_shoes"] = avoid_shoes
    if profile.preferred_formality is not None:
        taste["formality"] = profile.preferred_formality.value
    return taste or None


def personal_context_from_profile(
    profile: UserPreferenceProfile | None,
) -> FashionPersonalContext:
    if profile is None or not profile.has_signals():
        return FashionPersonalContext()
    notes: list[str] = []
    if profile.preferred_outfit_boldness:
        notes.append(f"boldness:{profile.preferred_outfit_boldness.value}")
    if profile.preferred_formality:
        notes.append(f"formality:{profile.preferred_formality.value}")
    disliked_attrs = [signal.value for signal in profile.disliked_shoe_categories]
    return FashionPersonalContext(
        preferred_colors=profile.flatten_favorite_colors(),
        disliked_colors=profile.flatten_disliked_colors(),
        preferred_styles=profile.flatten_preferred_styles(),
        disliked_attributes=disliked_attrs,
        evidence_notes=notes,
    )
