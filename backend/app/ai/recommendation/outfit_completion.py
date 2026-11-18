"""Detect and parse outfit-completion follow-up requests."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.ai.recommendation.active_outfit_state import ActiveOutfitState
from app.ai.recommendation.outfit_completeness import compute_missing_required_slots

_SLOT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bmatch(?:\s+me|\s+my|\s+the)?\s+(?:with\s+)?(?:a\s+)?(?:pair\s+of\s+)?shoes?\b", re.I), "shoes"),
    (re.compile(r"\bmatch(?:\s+me|\s+my|\s+the)?\s+(?:with\s+)?(?:a\s+)?bags?\b", re.I), "bag"),
    (re.compile(r"\bpair(?:\s+of)?\s+shoes?\b", re.I), "shoes"),
    (re.compile(r"\b(?:change|swap|replace)\s+only\s+(?:the\s+)?(?:pair\s+of\s+)?shoes?\b", re.I), "shoes"),
    (re.compile(r"\bkeep\s+(?:everything|all)(?:\s+else)?\s+except\s+(?:the\s+)?(?:jacket|blazer|coat|outerwear)\b", re.I), "outerwear"),
    (re.compile(r"\bkeep\s+(?:everything|all)(?:\s+else)?\s+except\s+(?:the\s+)?(?:shoes?|footwear|heels?)\b", re.I), "shoes"),
    (re.compile(r"\bkeep\s+(?:everything|all)(?:\s+else)?\s+except\s+(?:the\s+)?dress\b", re.I), "dress"),
    (re.compile(r"\b(?:also\s+)?need(?:\s+a|\s+some)?\s+(?:pair\s+of\s+)?shoes?\b", re.I), "shoes"),
    (re.compile(r"\badd(?:\s+a|\s+some)?\s+shoes?(?:\s+to\s+(?:this|the|my)\s+(?:look|outfit))?\b", re.I), "shoes"),
    (re.compile(r"הוסיפ[יי]?\s+נעליים"), "shoes"),
    (re.compile(r"תוסיפ[יי]?\s+נעליים"), "shoes"),
    (re.compile(r"תביא[יי]?\s+נעליים"), "shoes"),
    (re.compile(r"תחליפ[יי]?\s+נעליים"), "shoes"),
    (re.compile(r"תחליפ[יי]?\s+חולצה"), "top"),
    (re.compile(r"הוסיפ[יי]?\s+(?:תיק|אקססוריז)"), "bag"),
    (re.compile(r"\bwhat\s+shoes?\s+(?:go|work|match)\b", re.I), "shoes"),
    (re.compile(r"\b(?:find|show|suggest)\s+(?:me\s+)?(?:a\s+)?(?:pair\s+of\s+)?shoes?\b", re.I), "shoes"),
    (re.compile(r"\b(?:another|different|other|better)\s+(?:pair\s+of\s+)?shoes?\b", re.I), "shoes"),
    (re.compile(r"\bdo\s+i\s+have\s+(?:another\s+)?(?:pair\s+of\s+)?shoes?\b", re.I), "shoes"),
    (re.compile(r"\bwhat\s+(?:jacket|blazer|coat)\s+(?:would\s+)?(?:work|go|match)\b", re.I), "outerwear"),
    (re.compile(r"\b(?:add|include)\s+(?:some\s+)?accessories\b", re.I), "accessory"),
    (re.compile(r"\b(?:add|include)\s+(?:some\s+)?jewelry\b", re.I), "jewelry"),
    (re.compile(r"\blayer\s+it\b", re.I), "outerwear"),
    (re.compile(r"\b(?:also\s+)?need(?:\s+a|\s+some)?\s+bags?\b", re.I), "bag"),
    (re.compile(r"\badd(?:\s+a|\s+some)?\s+bags?\b", re.I), "bag"),
    (re.compile(r"\b(?:also\s+)?need(?:\s+a|\s+some)?\s+(?:jacket|outerwear|coat|blazer)\b", re.I), "outerwear"),
    (re.compile(r"\badd(?:\s+a|\s+some)?\s+(?:jacket|outerwear|coat|blazer)\b", re.I), "outerwear"),
    (re.compile(r"\bcomplete(?:\s+the|\s+this)?\s+(?:look|outfit)\b", re.I), "__auto__"),
    (re.compile(r"\bwhat(?:'s|\s+is)\s+missing\b", re.I), "__auto__"),
)

_WARDROBE_ONLY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bcheck\s+what\s+i\s+have\b", re.I),
    re.compile(r"\bfrom\s+my\s+wardrobe\b", re.I),
    re.compile(r"\buse\s+something\s+from\s+my\s+wardrobe\b", re.I),
    re.compile(r"\bwhat\s+do\s+i\s+have\b", re.I),
    re.compile(r"\bdo\s+i\s+have\b", re.I),
    re.compile(r"\bshow\s+me\s+what\s+i\s+have\b", re.I),
)

_ALTERNATIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\banother\s+(?:option|pair|one)\b", re.I),
    re.compile(r"\bdifferent\s+(?:option|pair|one)\b", re.I),
    re.compile(r"\bshow\s+me\s+another\b", re.I),
    re.compile(r"\bbetter\s+pair\b", re.I),
)

_REPLACE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:swap|change|replace)\b", re.I),
    re.compile(r"\b(?:find|show)\s+(?:me\s+)?(?:a\s+)?better\s+pair\b", re.I),
    re.compile(r"תחליפ[יי]?"),
)


@dataclass(frozen=True)
class OutfitCompletionRequest:
    """Structured outfit-completion intent for one or more slots."""

    slot: str
    wardrobe_only: bool = True
    replace_existing: bool = False
    remove_existing: bool = False
    show_alternatives: bool = False
    additional_slots: tuple[str, ...] = ()
    temperature_context: str | None = None

    @property
    def slots(self) -> tuple[str, ...]:
        """Return unique slots in request order."""
        return tuple(dict.fromkeys((self.slot, *self.additional_slots)))


def is_outfit_completion_message(message: str) -> bool:
    """Return True when the user is continuing an active outfit."""
    normalized = message.strip()
    if not normalized:
        return False
    if any(pattern.search(normalized) for pattern in _WARDROBE_ONLY_PATTERNS):
        return True
    return any(pattern.search(normalized) for pattern, _ in _SLOT_PATTERNS)


def parse_outfit_completion(
    message: str,
    *,
    active_outfit: ActiveOutfitState,
) -> OutfitCompletionRequest | None:
    """Parse a completion request against the current active outfit."""
    normalized = message.strip()
    if not normalized or not active_outfit.selected_items:
        return None

    wardrobe_only = any(pattern.search(normalized) for pattern in _WARDROBE_ONLY_PATTERNS)
    show_alternatives = any(pattern.search(normalized) for pattern in _ALTERNATIVE_PATTERNS)
    replace_existing = any(pattern.search(normalized) for pattern in _REPLACE_PATTERNS)

    slot: str | None = None
    for pattern, mapped_slot in _SLOT_PATTERNS:
        if pattern.search(normalized):
            slot = mapped_slot
            break

    if slot == "__auto__" or (wardrobe_only and slot is None):
        missing = compute_missing_required_slots(
            active_outfit.selected_items,
            goal=active_outfit.goal,
        )
        slot = missing[0] if missing else None

    if slot is None and wardrobe_only:
        missing = compute_missing_required_slots(
            active_outfit.selected_items,
            goal=active_outfit.goal,
        )
        slot = missing[0] if missing else "shoes"

    if slot is None or slot == "__auto__":
        return None

    if slot in active_outfit.selected_items and not replace_existing and not show_alternatives:
        if slot == "shoes" and any(pattern.search(normalized) for pattern in _ALTERNATIVE_PATTERNS):
            show_alternatives = True
        elif slot in active_outfit.locked_slots:
            replace_existing = False
        else:
            replace_existing = bool(re.search(r"\b(?:also|too|as well)\b", normalized, re.I))

    if slot in active_outfit.selected_items and (
        replace_existing or show_alternatives or any(pattern.search(normalized) for pattern in _ALTERNATIVE_PATTERNS)
    ):
        replace_existing = True
        show_alternatives = True

    if slot in active_outfit.selected_items and re.search(r"\bdifferent\b", normalized, re.I):
        replace_existing = True
        show_alternatives = True

    return OutfitCompletionRequest(
        slot=slot,
        wardrobe_only=True,
        replace_existing=replace_existing,
        show_alternatives=show_alternatives,
    )


__all__ = [
    "OutfitCompletionRequest",
    "is_outfit_completion_message",
    "parse_outfit_completion",
]
