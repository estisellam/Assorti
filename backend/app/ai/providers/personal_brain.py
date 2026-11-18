"""Personal Brain: structured preference context for the Fashion Brain. No PII."""

from __future__ import annotations

from app.ai.preference_learning.schemas import UserPreferenceProfile
from app.ai.providers.fashion import FashionPersonalContext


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
