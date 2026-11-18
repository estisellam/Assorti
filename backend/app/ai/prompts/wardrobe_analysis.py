"""Wardrobe analysis prompt template."""

from app.ai.prompts.base import PromptTemplate
from app.ai.prompts.system import GLOBAL_REQUIRED_CONTEXT, WARDROBE_ANALYSIS_JSON_CONTRACT
from app.ai.schemas.intent import AdelleIntent


def build_wardrobe_analysis_prompt_template() -> PromptTemplate:
    """Build the wardrobe analysis prompt template."""
    return PromptTemplate(
        intent=AdelleIntent.WARDROBE_ANALYSIS,
        task_description=(
            "Perform a professional wardrobe audit using statistics, the item catalog, and wardrobe_audit."
        ),
        required_context=GLOBAL_REQUIRED_CONTEXT,
        json_output_contract=WARDROBE_ANALYSIS_JSON_CONTRACT,
        intent_rules=(
            "Use wardrobe_audit observations and statistics as your primary source — never invent counts.",
            "Cite exact numbers from category_breakdown, color_distribution, and wardrobe_audit.",
            "Every claim must trace to wardrobe data (e.g. '7 white tops = 40% of tops').",
            "Identify strengths before gaps; explain why each gap matters for outfit combinations.",
            "Rank recommendations by impact using ranked_insights from wardrobe_audit when present.",
            "Shopping suggestions must explain what is missing, what it unlocks, and what it pairs with.",
            "For capsule requests, use wardrobe_audit capsule guidance and versatility anchors.",
            "Write as an experienced luxury stylist — elegant, precise, never generic.",
            "If usage frequency is unavailable, do not claim an item is rarely worn.",
        ),
        task_instructions=(
            "Answer the user's analysis question using wardrobe_audit, category counts, color distribution, "
            "and the item catalog. Open with a personal, data-backed overall assessment in 2-4 sentences. "
            "Prioritize the highest-impact improvements first. "
            "Never say 'your wardrobe leans heavily on X' without citing the exact count and percentage."
        ),
    )
