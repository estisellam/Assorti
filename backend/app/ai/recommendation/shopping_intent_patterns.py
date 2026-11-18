"""Detect general wardrobe shopping requests that need no clarification."""

from __future__ import annotations

import re

_GENERAL_WARDROBE_SHOPPING_PHRASES: tuple[str, ...] = (
    "what should i buy",
    "what to buy",
    "how can i improve my wardrobe",
    "improve my wardrobe",
    "wardrobe balance",
    "what is missing from my wardrobe",
    "what's missing from my wardrobe",
    "missing from my wardrobe",
    "what am i missing",
    "what do i need",
    "wardrobe gap",
    "wardrobe gaps",
    "fill a gap",
    "filling a gap",
    "shopping list",
    "worth buying",
    "need to buy",
    "help me shop",
    "shopping recommendation",
    "recommend purchase",
    "purchase recommendation",
    "capsule wardrobe",
    "investment piece",
    "essentials",
    "worth adding",
    "prioritize when shopping",
)

_GENERAL_SHOPPING_FOLLOW_UPS: frozenset[str] = frozenset(
    {
        "general",
        "a gap",
        "wardrobe gap",
        "gaps",
        "something missing",
        "missing piece",
        "wardrobe balance",
    }
)

_CATEGORY_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(shoes?|boots?|sneakers?|loafers?|heels?|flats?|sandals?)\b", re.I), "footwear"),
    (re.compile(r"\b(jacket|blazer|coat|trench|outerwear|parka)\b", re.I), "outerwear"),
    (re.compile(r"\b(trousers?|pants|chinos?|jeans|shorts|skirt)\b", re.I), "bottoms"),
    (re.compile(r"\b(dress(?:es)?|gown)\b", re.I), "dresses"),
    (re.compile(r"\b(shirts?|blouses?|tops?|tee|sweater|knit)\b", re.I), "tops"),
    (re.compile(r"\b(bag|handbag|tote|clutch)\b", re.I), "bags"),
    (re.compile(r"\b(accessor(?:y|ies)|scarf|belt|jewelry)\b", re.I), "accessories"),
)


def extract_shopping_category(message: str) -> str | None:
    """Return a shopping category when the user names a specific garment type."""
    for pattern, value in _CATEGORY_PATTERNS:
        if pattern.search(message):
            return value
    return None


def is_general_wardrobe_shopping_request(message: str) -> bool:
    """Return True when wardrobe intelligence can answer without clarification."""
    normalized = message.strip().lower()
    if not normalized:
        return False
    if normalized in _GENERAL_SHOPPING_FOLLOW_UPS:
        return True
    if extract_shopping_category(normalized) is not None:
        return False
    return any(phrase in normalized for phrase in _GENERAL_WARDROBE_SHOPPING_PHRASES)
