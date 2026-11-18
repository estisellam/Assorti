"""Conversation title helpers for display and auto-generation."""

from __future__ import annotations

import re

DEFAULT_CONVERSATION_TITLES: frozenset[str] = frozenset(
    {
        "new conversation",
        "new styling session",
    }
)


def is_default_conversation_title(title: str | None) -> bool:
    """Return True when the title is an unset placeholder."""
    if not title:
        return True
    return title.strip().lower() in DEFAULT_CONVERSATION_TITLES


def infer_conversation_title(
    *,
    content: str,
    explicit_intent: str | None = None,
    requested_occasion: str | None = None,
    requested_style: str | None = None,
    requested_season: str | None = None,
) -> str:
    """Derive a meaningful conversation title from the first user message."""
    normalized = content.strip().lower()

    if explicit_intent == "wardrobe_analysis" or "analyze my wardrobe" in normalized:
        return "Wardrobe Analysis"
    if explicit_intent == "shopping_recommendation" or "what should i buy" in normalized:
        return "Shopping Advice"
    if explicit_intent == "item_evaluation" or "evaluate how a new" in normalized:
        return "Match This Item"
    if explicit_intent == "style_question" or "color" in normalized and "wardrobe" in normalized:
        return "Color Advice"
    if "office" in normalized or requested_occasion in {"work", "office"}:
        return "Office Capsule Wardrobe"
    if "wedding" in normalized or requested_occasion == "wedding":
        if requested_style in {"bold", "editorial", "very_bold"} or "bold" in normalized:
            return "Bold Wedding Guest Look"
        return "Wedding Guest Outfit"
    if requested_occasion == "vacation" or "vacation" in normalized or "travel" in normalized:
        return "Summer Vacation Looks"
    if requested_season == "summer" or "summer outfit" in normalized:
        return "Summer Vacation Looks"
    if requested_season == "winter" or "winter outfit" in normalized:
        return "Winter Layering Looks"
    if "evening" in normalized or requested_occasion == "evening":
        return "Evening Styling Session"
    if explicit_intent == "outfit_recommendation" or "outfit" in normalized or "look" in normalized:
        if requested_style == "minimal":
            return "Modern Minimalist Look"
        if requested_style in {"bold", "editorial"}:
            return "Statement Outfit"
        return "Personal Styling Session"

    cleaned = re.sub(r"\s+", " ", content.strip())
    if not cleaned:
        return "Personal Styling Session"
    if len(cleaned) <= 42:
        return cleaned[0].upper() + cleaned[1:]
    return cleaned[:39].rstrip() + "..."


def display_conversation_title(title: str) -> str:
    """Return a polished title for UI display."""
    if is_default_conversation_title(title):
        return "Personal Styling Session"
    return title.strip()
