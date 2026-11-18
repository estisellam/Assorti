"""Lightweight post-processing for Adèle's visible messages."""

from __future__ import annotations

import re

from app.ai.persona.adele_laurent import (
    BANNED_AI_PHRASES,
    MAX_ASSISTANT_MESSAGE_WORDS,
    MIN_ASSISTANT_MESSAGE_WORDS,
)


def polish_assistant_message(message: str) -> tuple[str, list[str]]:
    """Trim length and remove robotic phrasing without changing structured fields."""
    repairs: list[str] = []
    polished = message.strip()

    for phrase in BANNED_AI_PHRASES:
        pattern = re.compile(re.escape(phrase), re.I)
        if pattern.search(polished):
            polished = pattern.sub("", polished)
            repairs.append(f"removed_phrase:{phrase}")
    polished = re.sub(r"\s{2,}", " ", polished).strip()

    words = polished.split()
    if len(words) > MAX_ASSISTANT_MESSAGE_WORDS:
        polished = " ".join(words[:MAX_ASSISTANT_MESSAGE_WORDS]).rstrip(",.;:!?") + "."
        repairs.append("trimmed_length")

    if polished and len(polished.split()) < MIN_ASSISTANT_MESSAGE_WORDS and "?" not in polished:
        repairs.append("short_message")

    return polished, repairs


def is_first_person(message: str) -> bool:
    """Return True when the message uses natural stylist first-person language."""
    lowered = message.lower()
    markers = (
        "i'd ",
        "i would ",
        "i think ",
        "i love ",
        "i'm ",
        "i actually ",
        "let's ",
        "אני ",
        "בחרתי",
        "עבורך",
    )
    return any(marker in lowered for marker in markers)


def maybe_append_outfit_closing(message: str, *, seed: str) -> str:
    """Occasionally append a natural closing line to outfit captions."""
    from app.ai.persona.expressions import OUTFIT_CLOSING_EXPRESSIONS, pick_phrase

    polished = message.strip()
    if not polished:
        return polished
    lowered = polished.lower()
    if any(closing.rstrip(".").lower() in lowered for closing in OUTFIT_CLOSING_EXPRESSIONS):
        return polished
    if pick_phrase(("skip", "skip", "skip", "append"), seed=f"closing-toggle:{seed}") == "skip":
        return polished
    closing = pick_phrase(OUTFIT_CLOSING_EXPRESSIONS, seed=f"closing:{seed}")
    if polished.endswith((".", "!", "?")):
        return f"{polished} {closing}"
    return f"{polished}. {closing}"


def word_count(message: str) -> int:
    """Count words in a message."""
    return len(message.split())
