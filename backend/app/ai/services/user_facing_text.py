"""Strip internal planner labels from text shown to the user."""

from __future__ import annotations

import re

_INTERNAL_LABEL = re.compile(
    r"\b(?:candidate(?:[_\s-]?id)?\s*)?C(?:[1-9]|1[0-2])\b"
    r"|\bcandidate(?:[_\s-]?id)?\s*[#:]?\s*\d+\b",
    re.IGNORECASE,
)
_EMPTY_PARENS = re.compile(r"\(\s*\)")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.;:!?])")
_MULTI_SPACE = re.compile(r"\s{2,}")
_SAFE_FALLBACK = "This look is the better fit."


def sanitize_user_facing_text(text: str | None) -> str:
    """Remove internal candidate ids and labels such as C1 or C2."""
    if not text:
        return ""
    if _INTERNAL_LABEL.search(text) is None:
        return text.strip()
    cleaned = _INTERNAL_LABEL.sub("", text)
    cleaned = _EMPTY_PARENS.sub("", cleaned)
    cleaned = _SPACE_BEFORE_PUNCT.sub(r"\1", cleaned)
    cleaned = _MULTI_SPACE.sub(" ", cleaned).strip(" \t\n\r,;:-—–")
    if len(cleaned.split()) < 4 or (cleaned[:1].islower() and not cleaned.startswith(("i ", "i'"))):
        return _SAFE_FALLBACK
    return cleaned
