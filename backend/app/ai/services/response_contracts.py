"""Action-specific checks for assistant text. No phrase blacklist."""

from __future__ import annotations

import logging
import re

from app.ai.services.hebrew_outfit_caption import is_garbled_hebrew
from app.ai.services.response_language import language_mismatch

logger = logging.getLogger(__name__)

_INTERNAL_LEAK = re.compile(
    r"\b(?:ranked wardrobe candidates|request_id|num_predict|engine_score|"
    r"candidate_index|normalized|fallback_provider|configur)\b",
    re.I,
)
_NUMERIC_SPECIFICITY = re.compile(
    r"\d+\s*[-–]\s*\d+\s*(?:סנטימטר|ס\"מ|cm|מ\"מ|mm)\b",
    re.I,
)
_COMMA_FRAGMENT = re.compile(r"^[^.]{0,40},[^.]{0,40},[^.]{0,40}\.?$")
_HEBREW_VERB = re.compile(
    r"בחר|לבש|החלפ|מתאים|עובד|לוק|כי|כדי|אם|אבל|וה"
)


def classify_assistant_failure(
    text: str,
    *,
    expected_language: str | None,
    response_type: str,
    has_outfit_ids: bool = False,
) -> str | None:
    """Return a validation_failure_reason, or None when the text is usable."""
    stripped = (text or "").strip()
    if not stripped:
        return "empty_output"
    if is_garbled_hebrew(stripped):
        return "malformed_output"
    if language_mismatch(stripped, expected_language):
        return "language_mismatch"
    if _INTERNAL_LEAK.search(stripped):
        return "malformed_output"
    if _NUMERIC_SPECIFICITY.search(stripped):
        return "unsupported_specificity"
    if _COMMA_FRAGMENT.match(stripped) and not _HEBREW_VERB.search(stripped):
        if re.search(r"\d", stripped):
            return "malformed_output"
    if response_type in {"outfit", "outfit_refinement"} and not has_outfit_ids:
        return "missing_required_outfit"
    if response_type == "outfit_refinement":
        outfit_terms = re.compile(
            r"לוק|שמלה|נעל|תיק|ז['׳]?קט|שכבה|חולצה|מכנס|outfit|look|dress|shoe|bag|jacket|layer",
            re.I,
        )
        if not outfit_terms.search(stripped):
            return "missing_required_outfit"
    return None


def localized_semantic_failure(language: str | None) -> str:
    if (language or "").startswith("he"):
        return "לא הצלחתי לנסח תשובה טובה הפעם. נסי לנסח שוב."
    return "I couldn't produce a useful answer this time. Please try again."
