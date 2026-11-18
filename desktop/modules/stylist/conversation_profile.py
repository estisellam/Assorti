"""Conversation preference profile for structured outfit-building answers."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

CLARIFICATION_OCCASION = "occasion"
CLARIFICATION_STYLE = "style"
CLARIFICATION_BOLDNESS = "boldness"
CLARIFICATION_SEASON = "season"
CLARIFICATION_FOOTWEAR = "footwear"
CLARIFICATION_TIME_OF_DAY = "time_of_day"
CLARIFICATION_FOLLOW_UP = "follow_up"

INTENT_OUTFIT = "outfit_recommendation"
INTENT_COLOR = "style_question"
INTENT_SHOPPING = "shopping_recommendation"
INTENT_MATCH = "item_evaluation"
INTENT_WARDROBE = "wardrobe_analysis"

OCCASION_CHOICES: tuple[tuple[str, str], ...] = (
    ("Wedding", "wedding"),
    ("Office", "work"),
    ("Dinner", "dinner"),
    ("Party", "party"),
    ("Weekend", "casual"),
    ("Vacation", "vacation"),
)

STYLE_CHOICES: tuple[tuple[str, str], ...] = (
    ("Classic", "classic"),
    ("Minimal", "minimal"),
    ("Quiet Luxury", "quiet_luxury"),
    ("Old Money", "old_money"),
    ("Colorful", "colorful"),
)

BOLDNESS_CHOICES: tuple[tuple[str, int], ...] = (
    ("Understated", 2),
    ("Refined", 3),
    ("Bold", 4),
    ("Very Bold", 5),
    ("Statement Look", 5),
)

SEASON_CHOICES: tuple[tuple[str, str], ...] = (
    ("Spring", "spring"),
    ("Summer", "summer"),
    ("Autumn", "autumn"),
    ("Winter", "winter"),
)

FOOTWEAR_CHOICES: tuple[tuple[str, str], ...] = (
    ("Heels", "heels"),
    ("Flats", "flats"),
)

_COLOR_ADVICE_SUGGESTIONS: tuple[tuple[str, str], ...] = (
    ("Missing colors", "Show me the most important missing colors in my wardrobe."),
    ("Best combinations", "What are the best color combinations from my wardrobe?"),
    ("Skin tone palettes", "Which colors in my wardrobe would suit my complexion best?"),
    ("Seasonal palettes", "Suggest seasonal color palettes based on my wardrobe."),
    ("Statement colors", "Which statement colors would elevate my current wardrobe?"),
    ("Neutral wardrobe", "How neutral is my wardrobe, and should I add more color?"),
    ("Accent colors", "What accent colors should I introduce next?"),
    ("Color mistakes", "Are there any color clashes or redundancies in my wardrobe?"),
)

_OUTFIT_BUILDER_SUGGESTIONS: tuple[tuple[str, str], ...] = (
    ("More bold", "Make it more bold."),
    ("More elegant", "Make it more elegant."),
    ("More casual", "Make it more casual."),
    ("More colorful", "Make it more colorful."),
    ("Swap shoes", "Suggest different shoes with this look."),
    ("Another look", "Show me another outfit option."),
)

_SHOPPING_SUGGESTIONS: tuple[tuple[str, str], ...] = (
    ("Should I buy this?", "Should I buy this piece for my wardrobe?"),
    ("Wardrobe gaps", "What wardrobe gaps should I prioritize when shopping?"),
    ("Compare items", "Help me compare potential purchases for my wardrobe."),
    ("Capsule wardrobe", "What essentials should I buy for a capsule wardrobe?"),
    ("Investment pieces", "Which investment pieces would elevate my wardrobe most?"),
)

_MATCH_ITEM_SUGGESTIONS: tuple[tuple[str, str], ...] = (
    ("Match these shoes", "What outfits work with these shoes in my wardrobe?"),
    ("Build around this dress", "Build an outfit around this dress."),
    ("Style this jacket", "How should I style this jacket with my wardrobe?"),
    ("What trousers fit?", "What trousers would pair well with this piece?"),
)

_WARDROBE_ANALYSIS_SUGGESTIONS: tuple[tuple[str, str], ...] = (
    ("Wardrobe strengths", "What are the strengths of my wardrobe?"),
    ("Weaknesses", "What weaknesses or gaps should I address?"),
    ("Capsule score", "How capsule-ready is my wardrobe?"),
    ("Most versatile items", "Which items in my wardrobe are the most versatile?"),
    ("Least used garments", "Which garments am I underusing?"),
)

_TIME_OF_DAY_PATTERN = re.compile(r"\b(daytime or evening|day or night)\b", re.I)
_OCCASION_QUESTION_PATTERN = re.compile(
    r"\b(occasion|dressing for|what are we dressing|where are we headed)\b",
    re.I,
)
_STYLE_QUESTION_PATTERN = re.compile(r"\b(classic or|bolder|what vibe|elegant or)\b", re.I)
_SEASON_QUESTION_PATTERN = re.compile(r"\b(season|weather)\b", re.I)
_FOOTWEAR_QUESTION_PATTERN = re.compile(r"\b(heels or flats|footwear)\b", re.I)
_COLOR_QUESTION_PATTERN = re.compile(
    r"\b(what colors|which colors|colors do you|colour do you|your colors)\b",
    re.I,
)


@dataclass
class ConversationProfile:
    """Accumulated user styling preferences within one outfit conversation."""

    occasion: str | None = None
    style: str | None = None
    season: str | None = None
    creativity_level: int | None = None
    footwear_preference: str | None = None
    colorful: bool = False
    minimal: bool = False
    classic: bool = False
    bold: bool = False

    def apply_chip(
        self,
        field_name: str,
        *,
        value: str | int,
    ) -> None:
        """Apply one structured clarification answer."""
        if field_name == CLARIFICATION_OCCASION and isinstance(value, str):
            self.occasion = value
        elif field_name == CLARIFICATION_STYLE and isinstance(value, str):
            if value == "colorful":
                self.colorful = True
                self.creativity_level = max(self.creativity_level or 0, 4)
            elif value == "minimal":
                self.minimal = True
                self.style = "minimal"
            elif value == "classic":
                self.classic = True
                self.style = "classic"
            else:
                self.style = value
        elif field_name == CLARIFICATION_BOLDNESS and isinstance(value, int):
            self.creativity_level = value
            self.bold = value >= 4
        elif field_name == CLARIFICATION_SEASON and isinstance(value, str):
            self.season = value
        elif field_name == CLARIFICATION_FOOTWEAR and isinstance(value, str):
            self.footwear_preference = value

    def to_message_payload(self) -> dict[str, Any]:
        """Serialize accumulated preferences for the backend message API."""
        payload: dict[str, Any] = {}
        if self.occasion:
            payload["requested_occasion"] = self.occasion
        if self.style:
            payload["requested_style"] = self.style
        if self.season:
            payload["requested_season"] = self.season
        if self.creativity_level is not None:
            payload["creativity_level"] = self.creativity_level
        return payload


def infer_pending_clarification_field(assistant_message: str) -> str | None:
    """Infer which clarification field Adèle is asking about."""
    content = assistant_message.strip()
    if not content.endswith("?"):
        return None
    if _COLOR_QUESTION_PATTERN.search(content):
        return None
    if _OCCASION_QUESTION_PATTERN.search(content):
        return CLARIFICATION_OCCASION
    if _STYLE_QUESTION_PATTERN.search(content):
        return CLARIFICATION_BOLDNESS if "bolder" in content.lower() else CLARIFICATION_STYLE
    if _TIME_OF_DAY_PATTERN.search(content):
        return CLARIFICATION_TIME_OF_DAY
    if _SEASON_QUESTION_PATTERN.search(content):
        return CLARIFICATION_SEASON
    if _FOOTWEAR_QUESTION_PATTERN.search(content):
        return CLARIFICATION_FOOTWEAR
    return None


def choices_for_field(field_name: str | None) -> tuple[tuple[str, str | int], ...]:
    """Return chip choices for a clarification field."""
    if field_name == CLARIFICATION_OCCASION:
        return OCCASION_CHOICES
    if field_name == CLARIFICATION_STYLE:
        return STYLE_CHOICES
    if field_name == CLARIFICATION_BOLDNESS:
        return BOLDNESS_CHOICES
    if field_name == CLARIFICATION_SEASON:
        return SEASON_CHOICES
    if field_name == CLARIFICATION_FOOTWEAR:
        return FOOTWEAR_CHOICES
    return ()


def suggestions_for_intent(
    intent: str | None,
    *,
    clarification_field: str | None = None,
) -> tuple[tuple[str, str], ...]:
    """Return intent-aware follow-up chips for the active conversation."""
    if clarification_field:
        return tuple(
            (label, str(value))
            for label, value in choices_for_field(clarification_field)
        )
    if intent == INTENT_OUTFIT:
        return _OUTFIT_BUILDER_SUGGESTIONS
    if intent == INTENT_COLOR:
        return _COLOR_ADVICE_SUGGESTIONS
    if intent == INTENT_SHOPPING:
        return _SHOPPING_SUGGESTIONS
    if intent == INTENT_MATCH:
        return _MATCH_ITEM_SUGGESTIONS
    if intent == INTENT_WARDROBE:
        return _WARDROBE_ANALYSIS_SUGGESTIONS
    return ()


def follow_up_choices_from_payload(
    structured_payload: dict[str, Any] | None,
) -> tuple[tuple[str, str], ...]:
    """Extract follow-up chip choices from a structured assistant payload."""
    if not structured_payload:
        return ()
    suggestions = structured_payload.get("follow_up_suggestions") or []
    choices: list[tuple[str, str]] = []
    for entry in suggestions:
        if not isinstance(entry, dict):
            continue
        label = str(entry.get("label") or "").strip()
        message = str(entry.get("message") or label).strip()
        if label and message:
            choices.append((label, message))
    return tuple(choices)
