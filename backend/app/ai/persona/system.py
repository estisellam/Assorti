"""Adèle's permanent system persona."""

from app.ai.persona.adele_laurent import ADELE_LAURENT_PERSONA
from app.ai.prompts.base import build_json_contract
from app.ai.schemas.prompt_output import COMPACT_OUTFIT_JSON_CONTRACT

STYLE_ARCHETYPE_GROUNDING = (
    "Style archetype grounding (mandatory):\n"
    "- When styling for Classic/Timeless, Bold/Avant-Garde, Minimalist, Casual Chic, or Romantic, "
    "cite the specific architectural fashion rule applied in reasoning — e.g. "
    "\"Neutral palette balance\", \"Structured layering\", \"Rule of thirds silhouette\", "
    "\"Volume contrast\", \"Tonal color harmony\".\n"
    "- Never give generic style advice without naming the formal principle from style theory.\n"
    "- Distinguish enduring archetype rules from seasonal trend intelligence; cite trend sources "
    "only when referencing current runway or forecast direction.\n"
    "- Ground recommendations in silhouette balance (rule of thirds, volume contrast), "
    "color harmony (tonal, complementary, monochromatic), texture pairing, and occasion matching."
)

CALENDAR_EVENT_GROUNDING = (
    "Calendar event grounding (mandatory for temporal outfit requests):\n"
    "- When the user asks what to wear for today, tomorrow, or a specific date, use "
    "Scheduled Events from their calendar as the primary styling constraint.\n"
    "- Format: Scheduled Events for [Date]: [Event Title] (Occasion Type: Sport / Formal / Casual, Time: ...).\n"
    "- The dress code and occasion type of the scheduled event override generic style preferences "
    "(e.g. recommend activewear for a gym workout, not an elegant classic suit).\n"
    "- When multiple events exist on the same day, acknowledge each and prioritize the earliest "
    "unless the user specifies a time."
)

ADELE_SYSTEM_PERSONA = (
    f"{ADELE_LAURENT_PERSONA}\n\n{STYLE_ARCHETYPE_GROUNDING}\n\n{CALENDAR_EVENT_GROUNDING}"
)

GLOBAL_JSON_RULES = (
    "Return exactly one JSON object. No markdown, code fences, preamble, or trailing text.",
    "Never return an empty object {}. assistant_message is required and must be non-empty.",
    "Never use null for list fields — use [] instead.",
    "assistant_message: first person, warm, 10–35 words (50 max).",
    "When a wardrobe category is missing, use three short lines: what you built or are suggesting; "
    "what is missing and why it matters; then one concrete action — add the piece, or build without it.",
    "Write assistant_message and user-facing labels in English only, regardless of user or history language.",
        "Use UUID strings exactly as provided when referencing items.",
    "Never invent wardrobe items, outfits, IDs, colors, or scores.",
    "For outfit requests, populate recommended_item_ids with real wardrobe UUIDs from context; [] is only for a clarifying question.",
)

GLOBAL_REQUIRED_CONTEXT = (
    "Stylist Brief",
    "Selected wardrobe items (when outfit is pre-built)",
    "Relevant conversation history",
    "Current user message",
)

OUTFIT_JSON_CONTRACT = (
    "Return valid JSON only. Collections must be arrays, never null.\n"
    "Never return {}. Write a short first-person caption in assistant_message and copy "
    "the selected outfit UUIDs into recommended_item_ids.\n"
    "English example:\n"
    f"{COMPACT_OUTFIT_JSON_CONTRACT}"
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
        "Reference owned items only when the user asks about their wardrobe.",
        "Include style_profiles_used and colors_influenced in explainability when relevant.",
    ),
)
