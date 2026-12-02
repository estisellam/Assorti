"""Deterministic Hebrew style-Q fallback when llama3.2 emits broken Hebrew."""

from __future__ import annotations

import re

from app.ai.services.hebrew_outfit_caption import is_garbled_hebrew
from app.ai.services.response_language import language_mismatch

_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_LEAK_MARKERS = (
    "John Doe",
    "recommended_item_ids",
    "Active intent:",
    "Fashion Knowledge",
    "candidate_id",
)
_VALID_SHORT_HEBREW = frozenset(
    {
        "כן.",
        "כן",
        "לא.",
        "לא",
        "תלוי.",
        "תלוי",
    }
)
_REPEATED_FRAGMENT = re.compile(r"(.{4,30})\1{2,}", re.DOTALL)


def hebrew_style_fallback(question: str) -> str:
    """Recovery copy when llama Hebrew is unusable. Uses the same grounded composer."""
    from app.ai.styling.knowledge_composer import compose_grounded_style_answer
    from app.ai.styling.style_question import classify_style_question

    plan = classify_style_question(question, locale="he")
    grounded = compose_grounded_style_answer(question, plan)
    if grounded is not None:
        return grounded.text
    return "אדל יצאה לרגע לחופשה קצרה 🌴 — תחזרי עוד מעט עם המלצות שתוציאי עליהן את העיניים."


def english_style_fallback(question: str) -> str:
    from app.ai.styling.knowledge_composer import compose_grounded_style_answer
    from app.ai.styling.style_question import classify_style_question

    plan = classify_style_question(question, locale="en")
    grounded = compose_grounded_style_answer(question, plan)
    if grounded is not None:
        return grounded.text
    return "Adèle has stepped out for a moment 🌴 — she'll be back shortly with styling ideas just for you."


def style_answer_needs_fallback(message: str, *, user_message: str, expected_locale: str | None = None) -> bool:
    stripped = (message or "").strip()
    if not stripped:
        return True
    if is_garbled_hebrew(stripped):
        return True
    if any(marker in stripped for marker in _LEAK_MARKERS):
        return True
    if _UUID.search(stripped):
        return True
    if stripped.startswith("{") and "assistant_message" in stripped:
        return True
    if expected_locale != "en" and re.search(r"[^\u0000-\u007f֐-׿\s.,!?'\"׳״\-—:()]", stripped):
        return True
    hebrew_chars = len(re.findall(r"[֐-׿]", stripped))
    # Use language_mismatch (45% threshold) instead of rejecting any Hebrew char in
    # an English response — llama3.2 often emits curly quotes or punctuation that
    # fall in the Hebrew Unicode block (U+05F3/U+05F4) without the response being Hebrew.
    if expected_locale == "en" and language_mismatch(stripped, "en"):
        return True
    user_hebrew = expected_locale == "he" or (expected_locale is None and any("֐" <= char <= "׿" for char in (user_message or "")))
    if user_hebrew and stripped in _VALID_SHORT_HEBREW:
        return False
    if user_hebrew and stripped.startswith(("אני רוצה ", "רוצה ")):
        return True
    if _REPEATED_FRAGMENT.search(stripped):
        return True
    if user_hebrew and hebrew_chars < 12:
        return True
    if user_hebrew and stripped.endswith((",", '"', "\\", "של", "ו", "עם", "את", "ל")):
        return True
    return False
