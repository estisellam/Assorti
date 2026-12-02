"""Adèle's permanent system persona."""

from app.ai.persona.system import ADELE_SYSTEM_PERSONA, CALENDAR_EVENT_GROUNDING, STYLE_ARCHETYPE_GROUNDING
from app.ai.prompts.base import build_json_contract
from app.ai.schemas.prompt_output import COMPACT_OUTFIT_JSON_CONTRACT

GLOBAL_JSON_RULES = (
    "Return exactly one JSON object. No markdown, code fences, preamble, or trailing text.",
    "Never return an empty object {}. assistant_message is required and must be non-empty.",
    "Never use null for list fields — use [] instead.",
    "assistant_message: first person, warm, 10–35 words (50 max).",
    "Write assistant_message and user-facing labels in English only, regardless of user or history language.",
        "Use UUID strings exactly as provided when referencing items.",
    "Never invent wardrobe items, outfits, IDs, colors, or scores.",
    "Never mention internal candidate labels or ids (C1, C2, candidate_id) in assistant_message or any user-facing text. Describe the clothes, not the planner.",
    "For outfit requests, populate recommended_item_ids with real wardrobe UUIDs from context; [] is only for a clarifying question.",
)

OUTFIT_JSON_CONTRACT = (
    "Return valid JSON only. Collections must be arrays, never null.\n"
    "Never return {}. Write a short first-person caption in assistant_message and copy "
    "the selected outfit UUIDs into recommended_item_ids.\n"
    "English example:\n"
    f"{COMPACT_OUTFIT_JSON_CONTRACT}"
)

GLOBAL_REQUIRED_CONTEXT = (
    "Stylist Brief",
    "Selected wardrobe items (when outfit is pre-built)",
    "Relevant conversation history",
    "Current user message",
)

WARDROBE_ANALYSIS_JSON_CONTRACT = build_json_contract(
    required_fields=(
        "assistant_message",
        "wardrobe_gaps",
        "missing_categories",
        "confidence",
    ),
    optional_fields=(
        "recommended_item_ids",
        "item_recommendations",
        "recommended_outfit_ids",
        "outfit_recommendations",
        "shopping_recommendations",
        "explanations",
        "confidence_breakdown",
        "explainability",
    ),
    notes=(
        "Base analysis on wardrobe statistics, not assumptions.",
        "wardrobe_gaps must include structured gap entries with gap_type, description, and severity.",
        "Highlight underrepresented categories and color imbalances when relevant.",
    ),
)

SHOPPING_JSON_CONTRACT = build_json_contract(
    required_fields=(
        "assistant_message",
        "shopping_recommendations",
        "confidence",
    ),
    optional_fields=(
        "wardrobe_gaps",
        "missing_categories",
        "recommended_item_ids",
        "item_recommendations",
        "recommended_outfit_ids",
        "outfit_recommendations",
        "explanations",
        "confidence_breakdown",
        "explainability",
    ),
    notes=(
        "Every shopping recommendation must include category, priority, related_styles, estimated_impact, and reasoning.",
        "Do not recommend specific brands unless the user supplied them.",
    ),
)

ITEM_EVALUATION_JSON_CONTRACT = build_json_contract(
    required_fields=(
        "assistant_message",
        "recommended_item_ids",
        "confidence",
    ),
    optional_fields=(
        "item_recommendations",
        "recommended_outfit_ids",
        "outfit_recommendations",
        "missing_categories",
        "shopping_recommendations",
        "explanations",
        "confidence_breakdown",
        "explainability",
        "wardrobe_gaps",
    ),
    notes=(
        "Evaluate the supplied item metadata against the user's existing wardrobe.",
        "Recommend pairings using owned item IDs only with full scoring and explainability.",
    ),
)

STYLE_QA_JSON_CONTRACT = build_json_contract(
    required_fields=(
        "assistant_message",
        "confidence",
    ),
    optional_fields=(
        "recommended_item_ids",
        "item_recommendations",
        "recommended_outfit_ids",
        "outfit_recommendations",
        "missing_categories",
        "shopping_recommendations",
        "explanations",
        "confidence_breakdown",
        "explainability",
        "wardrobe_gaps",
    ),
    notes=(
        "Answer the style question directly and clearly.",
        "Write assistant_message in English only.",
        "Reference owned items only when the user asks about their wardrobe.",
        "For general style questions, recommended_item_ids must be [] when included; never invent wardrobe IDs.",
        "Include style_profiles_used and colors_influenced in explainability when relevant.",
    ),
)
