"""Occasion role and dress-code extraction for outfit consultations."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from uuid import UUID

from app.ai.schemas.wardrobe_context import WardrobeItemContext

logger = logging.getLogger(__name__)

_ROLE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:i(?:'m| am)|as)\s+(?:the\s+)?bride\b", re.I), "bride"),
    (re.compile(r"\b(?:i(?:'m| am)|as)\s+(?:the\s+)?groom\b", re.I), "groom"),
    (re.compile(r"\bbridesmaid\b", re.I), "bridesmaid"),
    (re.compile(r"\bwedding\s+guest\b", re.I), "guest"),
    (re.compile(r"\b(?:i(?:'m| am)|as)\s+(?:a\s+)?guest\b", re.I), "guest"),
)

_DRESS_CODE_BY_ROLE: dict[str, str] = {
    "bride": "bridal",
    "groom": "formal",
    "guest": "wedding_guest",
    "bridesmaid": "wedding_guest",
}

_BRIDAL_ITEM_PATTERN = re.compile(
    r"\b(wedding|bridal|bride|ceremony|gown)\b",
    re.I,
)
_BRIDAL_COLOR_PATTERN = re.compile(
    r"\b(white|ivory|cream|champagne|off[- ]white)\b",
    re.I,
)


def extract_participant_role(text: str) -> str | None:
    """Extract wedding participant role from free text."""
    normalized = text.strip()
    if not normalized:
        return None
    for pattern, role in _ROLE_PATTERNS:
        if pattern.search(normalized):
            return role
    return None


def derive_dress_code(
    *,
    participant_role: str | None,
    occasion: str | None,
) -> str | None:
    """Map role and occasion to a dress-code bucket."""
    if participant_role:
        return _DRESS_CODE_BY_ROLE.get(participant_role)
    if occasion == "wedding":
        return "wedding_guest"
    return None


def is_bridal_suitable_item(item: WardrobeItemContext) -> bool:
    """Return True when a wardrobe item could serve as bridal attire."""
    descriptor = f"{item.category} {item.name} {item.color or ''}".lower()
    if _BRIDAL_ITEM_PATTERN.search(descriptor):
        return True
    category = item.category.lower()
    if "dress" in category and _BRIDAL_COLOR_PATTERN.search(descriptor):
        return True
    return False


@dataclass(frozen=True)
class OccasionWardrobeAssessment:
    """Outcome of checking whether the wardrobe can satisfy an occasion role."""

    is_suitable: bool
    reason: str | None = None
    closest_item_ids: tuple[UUID, ...] = ()
    missing_pieces: tuple[str, ...] = ()


def assess_occasion_wardrobe_fit(
    *,
    participant_role: str | None,
    dress_code: str | None,
    wardrobe_items: list[WardrobeItemContext],
) -> OccasionWardrobeAssessment | None:
    """Assess wardrobe suitability for role-specific occasions such as bridal dressing."""
    if participant_role != "bride" and dress_code != "bridal":
        return None

    bridal_items = [item for item in wardrobe_items if is_bridal_suitable_item(item)]
    if bridal_items:
        return OccasionWardrobeAssessment(is_suitable=True)

    formal_dresses = [
        item
        for item in wardrobe_items
        if "dress" in item.category.lower()
    ]
    missing = ("Bridal gown or ceremony dress",)
    if not formal_dresses:
        missing = ("Bridal gown or formal ceremony dress", "Formal bridal shoes", "Bridal accessories")
    return OccasionWardrobeAssessment(
        is_suitable=False,
        reason="no_bridal_wardrobe_match",
        closest_item_ids=tuple(item.id for item in formal_dresses[:3]),
        missing_pieces=missing,
    )


def log_outfit_request_state(
    *,
    conversation_id: UUID | None,
    source: str,
    occasion: str | None,
    participant_role: str | None,
    dress_code: str | None,
    style: str | None,
    season: str | None,
    creativity_level: int | None,
    footwear_preference: str | None,
    constraints: tuple[str, ...],
    pending_field: str | None,
    active: bool,
) -> None:
    """Emit the complete outfit consultation slot state before generation."""
    logger.info(
        "outfit_request_state "
        "conversation_id=%s source=%s active=%s pending_field=%s "
        "occasion=%s participant_role=%s dress_code=%s style=%s season=%s "
        "creativity_level=%s footwear_preference=%s constraints=%s",
        str(conversation_id) if conversation_id is not None else None,
        source,
        active,
        pending_field,
        occasion,
        participant_role,
        dress_code,
        style,
        season,
        creativity_level,
        footwear_preference,
        list(constraints),
    )


def bridal_wardrobe_gap_message(
    *,
    assessment: OccasionWardrobeAssessment,
) -> str:
    """Return a user-facing explanation when the wardrobe lacks bridal attire."""
    missing = ", ".join(assessment.missing_pieces) if assessment.missing_pieces else "bridal pieces"
    message = (
        "I still have your bridal brief in mind, but your wardrobe doesn't currently include "
        f"a suitable bridal look. You may be missing: {missing}."
    )
    if assessment.closest_item_ids:
        message += (
            " I can suggest the closest formal options you do have, recommend pieces to shop for, "
            "or help you refine the direction if you'd like."
        )
    return message


__all__ = [
    "OccasionWardrobeAssessment",
    "assess_occasion_wardrobe_fit",
    "bridal_wardrobe_gap_message",
    "derive_dress_code",
    "extract_participant_role",
    "is_bridal_suitable_item",
    "log_outfit_request_state",
]
