"""Allowlisted sanitization for wardrobe context payloads."""

from typing import Any

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import WardrobeContext
from app.ai.security.data_minimization import (
    FORBIDDEN_LLM_CONTEXT_FIELDS,
    sanitize_context_payload,
)

INTENT_ALLOWED_SECTIONS: dict[AdelleIntent, frozenset[str]] = {
    AdelleIntent.OUTFIT_RECOMMENDATION: frozenset(
        {
            "intent",
            "user_preferences",
            "wardrobe_summary",
            "wardrobe_items",
            "favorite_items",
            "favorite_outfits",
            "learned_preferences",
            "style_knowledge",
            "conversation_history",
            "item_evaluation_metadata",
            "calendar_event",
            "scheduled_events",
            "styling_target_date",
        }
    ),
    AdelleIntent.WARDROBE_ANALYSIS: frozenset(
        {
            "intent",
            "user_preferences",
            "wardrobe_summary",
            "category_breakdown",
            "color_distribution",
            "season_distribution",
            "underrepresented_categories",
            "favorite_items",
            "recently_added",
            "wardrobe_items",
            "wardrobe_audit",
            "learned_preferences",
            "conversation_history",
        }
    ),
    AdelleIntent.SHOPPING_RECOMMENDATION: frozenset(
        {
            "intent",
            "user_preferences",
            "wardrobe_summary",
            "category_breakdown",
            "color_distribution",
            "underrepresented_categories",
            "wardrobe_items",
            "learned_preferences",
            "style_knowledge",
            "conversation_history",
        }
    ),
    AdelleIntent.ITEM_EVALUATION: frozenset(
        {
            "intent",
            "user_preferences",
            "wardrobe_summary",
            "item_evaluation_metadata",
            "wardrobe_items",
            "favorite_items",
            "learned_preferences",
            "style_knowledge",
            "conversation_history",
        }
    ),
    AdelleIntent.STYLE_QUESTION: frozenset(
        {
            "intent",
            "user_preferences",
            "style_knowledge",
            "conversation_history",
        }
    ),
}


def _deep_sanitize(value: Any) -> Any:
    if isinstance(value, dict):
        return sanitize_context_payload(
            {key: _deep_sanitize(nested) for key, nested in value.items()}
        )
    if isinstance(value, list):
        return [_deep_sanitize(item) for item in value]
    return value


def sanitize_wardrobe_context(context: WardrobeContext) -> dict[str, object]:
    """Return an intent-aware, allowlisted, sanitized context dictionary."""
    payload = context.model_dump(mode="json")
    allowed = INTENT_ALLOWED_SECTIONS[context.intent]
    filtered = {key: payload[key] for key in allowed if key in payload}
    sanitized = _deep_sanitize(filtered)
    for forbidden in FORBIDDEN_LLM_CONTEXT_FIELDS:
        sanitized.pop(forbidden, None)
    return sanitized
