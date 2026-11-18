"""Supported Adèle conversation intents."""

from enum import Enum


_EXPLICIT_INTENT_ALIASES = {
    "build_outfit": "outfit_recommendation",
    "recommend_outfit": "outfit_recommendation",
    "create_outfit": "outfit_recommendation",
    "outfit": "outfit_recommendation",
    "style_me": "outfit_recommendation",
}


class AdelleIntent(str, Enum):
    """High-level intent categories routed to dedicated prompt templates."""

    OUTFIT_RECOMMENDATION = "outfit_recommendation"
    WARDROBE_ANALYSIS = "wardrobe_analysis"
    SHOPPING_RECOMMENDATION = "shopping_recommendation"
    ITEM_EVALUATION = "item_evaluation"
    STYLE_QUESTION = "style_question"

    @classmethod
    def from_optional_value(cls, value: "AdelleIntent | str | None") -> "AdelleIntent | None":
        """Parse an explicit intent supplied by a client quick action."""
        if value is None:
            return None
        if isinstance(value, AdelleIntent):
            return value
        normalized = value.strip().lower().replace(" ", "_").replace("-", "_")
        normalized = _EXPLICIT_INTENT_ALIASES.get(normalized, normalized)
        try:
            return cls(normalized)
        except ValueError:
            return None
