"""Warm conversational closures that should not trigger styling pipelines."""

from __future__ import annotations

import re

from app.ai.recommendation.outfit_request_state import is_outfit_confirmation
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

_STYLING_CONTINUATION_MARKERS: tuple[str, ...] = (
    "build",
    "create",
    "outfit",
    "look for",
    "match",
    "add ",
    "change",
    "swap",
    "different",
    "another",
    "more ",
    "less ",
    "bolder",
    "elegant",
    "shoes",
    "bag",
    "jacket",
    "try again",
    "save",
)

_GRATITUDE_PATTERN = re.compile(
    r"^(?:"
    r"thanks?(?:\s+you|\s+ad[eè]le|\s+so\s+much|\s+a\s+lot)?|"
    r"thank\s+you(?:\s+ad[eè]le|\s+so\s+much|\s+a\s+lot)?|"
    r"merci|"
    r"cheers|"
    r"much\s+appreciated|"
    r"that's\s+perfect|"
    r"that\s+is\s+perfect|"
    r"perfect,?\s+thanks|"
    r"perfect\.?\s*$|"
    r"i\s+love\s+(?:it|this|the\s+look|that)|"
    r"love\s+(?:it|this|the\s+look)|"
    r"you(?:'re|\s+are)\s+(?:amazing|cool|great|wonderful|the\s+best|lovely|brilliant|incredible)|"
    r"you\s+rock|"
    r"well\s+done|"
    r"great\s+job|"
    r"good\s+night|"
    r"have\s+a\s+(?:good|lovely|nice)\s+(?:day|evening|night)"
    r")(?:[.!,?\s]+|$)",
    re.I,
)

_NEGATIVE_OUTFIT_CONTEXT = re.compile(
    r"\b("
    r"thanks\s+for\s+(?:the|this|your)\s+(?:look|outfit|help|advice)|"
    r"how\s+do\s+i\s+look|"
    r"i\s+like\s+(?:this|the|your)\s+(?:look|outfit)|"
    r"love\s+this\s+(?:look|outfit)"
    r")\b",
    re.I,
)

_WARM_RESPONSES: tuple[str, ...] = (
    "You're very welcome — I'm glad it feels right.",
    "Merci. It was a pleasure styling this with you.",
    "I'm so glad you love it. Enjoy wearing it.",
    "That means a great deal — thank you.",
    "Très bien. I'm here whenever you'd like to refine the look.",
    "Wonderful. Take your time with it, and come back when you're ready for more.",
)


def is_conversational_closure_message(
    message: str,
    *,
    history: list[ConversationHistoryEntry] | None = None,
    has_active_outfit: bool = False,
    pending_clarification: bool = False,
) -> bool:
    """Return True when the user is closing the conversation, not requesting styling."""
    normalized = message.strip()
    if not normalized or pending_clarification:
        return False
    if is_outfit_confirmation(normalized) and not _looks_like_gratitude(normalized):
        return False
    if _contains_styling_continuation(normalized):
        return False
    if _NEGATIVE_OUTFIT_CONTEXT.search(normalized):
        return True
    if _looks_like_gratitude(normalized):
        return True
    if has_active_outfit and normalized.lower() in {"perfect.", "perfect", "love it.", "love it", "i love it."}:
        return True
    if history and _follows_generated_outfit(history) and _looks_like_gratitude(normalized):
        return True
    return False


def conversational_response_for_message(
    message: str,
    *,
    user_first_name: str | None = None,
    seed: str = "",
) -> str:
    """Return a warm stylist closure line."""
    from app.ai.persona.expressions import pick_phrase, personalize_with_name

    base = pick_phrase(_WARM_RESPONSES, seed=seed or message)
    if user_first_name:
        return personalize_with_name(base, user_first_name, seed=seed)
    return base


def _looks_like_gratitude(message: str) -> bool:
    return bool(_GRATITUDE_PATTERN.match(message.strip()))


def _contains_styling_continuation(message: str) -> bool:
    lowered = message.lower()
    return any(marker in lowered for marker in _STYLING_CONTINUATION_MARKERS)


def _follows_generated_outfit(history: list[ConversationHistoryEntry]) -> bool:
    for entry in reversed(history):
        if entry.role == "assistant" and entry.outfit_generated:
            return True
        if entry.role == "user":
            break
    return False


__all__ = [
    "conversational_response_for_message",
    "is_conversational_closure_message",
]
