"""Deterministic style extraction from natural language."""

from __future__ import annotations

import re

from app.ai.recommendation.outfit_request_state import extract_color_constraints
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry
from app.ai.style_knowledge.style_registry import (
    ResolvedStyleProfile,
    get_style_profile,
    resolve_style_id,
)

_STYLE_PHRASE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bquiet luxury\b", re.I), "quiet_luxury"),
    (re.compile(r"\bold money\b", re.I), "old_money"),
    (re.compile(r"\bparisian(?:\s+chic)?\b", re.I), "parisian_chic"),
    (re.compile(r"\bstreetwear\b", re.I), "streetwear"),
    (re.compile(r"\bromantic\b", re.I), "romantic"),
    (re.compile(r"\bminimal(?:ist)?\b", re.I), "minimal"),
    (re.compile(r"\bclassic\b", re.I), "classic"),
    (re.compile(r"\btimeless\b", re.I), "classic"),
    (re.compile(r"\bsmart casual\b", re.I), "smart_casual"),
    (re.compile(r"\bbusiness formal\b", re.I), "business"),
    (re.compile(r"\bbusiness casual\b", re.I), "smart_casual"),
    (re.compile(r"\bboho\b", re.I), "boho"),
    (re.compile(r"\bcottagecore\b", re.I), "boho"),
    (re.compile(r"\bcoastal\b", re.I), "casual"),
    (re.compile(r"\bathleisure\b", re.I), "sporty"),
    (re.compile(r"\by2k\b", re.I), "streetwear"),
    (re.compile(r"\bdark academia\b", re.I), "dark_academia"),
    (re.compile(r"\blight academia\b", re.I), "light_academia"),
    (re.compile(r"\bedgy\b", re.I), "streetwear"),
    (re.compile(r"\bgrunge\b", re.I), "streetwear"),
    (re.compile(r"\bmonochrome\b", re.I), "minimal"),
    (re.compile(r"\bcolor blocking\b", re.I), "bold"),
    (re.compile(r"\bwedding guest\b", re.I), "evening"),
    (re.compile(r"\bluxury casual\b", re.I), "quiet_luxury"),
    (re.compile(r"\bscandinavian\b", re.I), "scandinavian"),
    (re.compile(r"\bpreppy\b", re.I), "classic"),
    (re.compile(r"\bfeminine\b", re.I), "romantic"),
    (re.compile(r"\bcasual chic\b", re.I), "smart_casual"),
    (re.compile(r"\boffice chic\b", re.I), "business"),
)

_BLEND_PATTERN = re.compile(
    r"\b(?P<primary>[a-z\s]+?)\s+(?:but|with|and)\s+(?:a\s+)?(?P<secondary>[a-z\s]+?)(?:\s+look|\s+outfit|\s+vibe|\b|$)",
    re.I,
)

_FORMALITY_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bnot too formal\b", re.I), "casual"),
    (re.compile(r"\bmore formal\b", re.I), "formal"),
    (re.compile(r"\bmore casual\b", re.I), "casual"),
    (re.compile(r"\bcomfortable\b", re.I), "casual"),
)


def detect_style_from_message(message: str) -> ResolvedStyleProfile | None:
    """Extract the strongest style signal from one message."""
    normalized = message.strip()
    if not normalized:
        return None

    primary: str | None = None
    secondary: str | None = None
    blend = _BLEND_PATTERN.search(normalized)
    if blend:
        primary = resolve_style_id(blend.group("primary"))
        secondary = resolve_style_id(blend.group("secondary"))

    if primary is None:
        for pattern, style_id in _STYLE_PHRASE_PATTERNS:
            if pattern.search(normalized):
                primary = style_id
                break

    if primary is None:
        tokens = re.findall(r"[a-z]+", normalized.lower())
        for token in tokens:
            resolved = resolve_style_id(token)
            if resolved is not None:
                primary = resolved
                break

    if primary is None:
        return None

    formality_hint = None
    for pattern, hint in _FORMALITY_PATTERNS:
        if pattern.search(normalized):
            formality_hint = hint
            break

    return ResolvedStyleProfile(
        primary_style=primary,
        secondary_style=secondary,
        profile=get_style_profile(primary),
        formality_hint=formality_hint,
        color_direction=extract_color_constraints(normalized),
    )


def resolve_style_from_conversation(
    message: str,
    *,
    history: list[ConversationHistoryEntry] | None = None,
    persisted_style: str | None = None,
) -> str | None:
    """Resolve style from the latest message, history, or persisted session state."""
    detected = detect_style_from_message(message)
    if detected is not None:
        return detected.primary_style

    if persisted_style:
        resolved = resolve_style_id(persisted_style)
        if resolved:
            return resolved

    if history:
        for entry in reversed(history):
            if entry.role != "user":
                continue
            prior = detect_style_from_message(entry.content)
            if prior is not None:
                return prior.primary_style
    return None


__all__ = [
    "detect_style_from_message",
    "resolve_style_from_conversation",
]
