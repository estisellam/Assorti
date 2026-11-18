"""Data minimization rules for LLM context assembly."""

FORBIDDEN_LLM_CONTEXT_FIELDS: frozenset[str] = frozenset(
    {
        "password",
        "password_hash",
        "access_token",
        "refresh_token",
        "jwt",
        "authorization",
        "api_key",
        "remote_ai_api_key",
        "email",
        "phone",
        "phone_number",
        "user_id",
        "address",
        "birth_date",
        "postal_code",
        "created_by",
        "updated_by",
        "audit_log",
        "internal_notes",
        "image_base64",
        "images",
    }
)

ALLOWED_LLM_CONTEXT_SECTIONS: tuple[str, ...] = (
    "user_display_name",
    "style_preferences",
    "learned_user_preferences",
    "wardrobe_summary",
    "category_breakdown",
    "color_distribution",
    "favorite_items",
    "favorite_outfits",
    "recently_added_items",
    "wardrobe_catalog",
    "outfit_catalog",
    "style_knowledge_snapshot",
    "conversation_history",
    "current_user_message",
    "item_evaluation_metadata",
)


def sanitize_context_payload(payload: dict[str, object]) -> dict[str, object]:
    """Remove forbidden fields before sending context to an LLM."""
    sanitized: dict[str, object] = {}
    for key, value in payload.items():
        if key in FORBIDDEN_LLM_CONTEXT_FIELDS:
            continue
        sanitized[key] = value
    return sanitized
