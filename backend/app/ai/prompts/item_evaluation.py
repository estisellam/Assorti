"""New clothing item evaluation prompt template."""

from app.ai.prompts.base import PromptTemplate
from app.ai.prompts.system import GLOBAL_REQUIRED_CONTEXT, ITEM_EVALUATION_JSON_CONTRACT
from app.ai.schemas.intent import AdelleIntent


def build_item_evaluation_prompt_template() -> PromptTemplate:
    """Build the new item evaluation prompt template."""
    return PromptTemplate(
        intent=AdelleIntent.ITEM_EVALUATION,
        task_description=(
            "Evaluate a new clothing item described by user-supplied metadata and explain how it fits the wardrobe."
        ),
        required_context=(
            *GLOBAL_REQUIRED_CONTEXT,
            "New item metadata (category, color, season, occasion, style, brand, description)",
        ),
        json_output_contract=ITEM_EVALUATION_JSON_CONTRACT,
        intent_rules=(
            "Use only the supplied item metadata. Do not infer visual details from an image.",
            "When a temporary uploaded garment is present, act as a luxury shopping advisor.",
            "Echo the purchase verdict and conclusion from the Stylist Brief editorial guidance.",
            "Never mention scores, compatibility percentages, metadata, or analysis.",
            "Recommend pairings using owned item names only.",
            "State clearly if the wardrobe already has similar items.",
        ),
        task_instructions=(
            "Assess wardrobe value for a garment the client is considering buying. "
            "Give a warm editorial verdict in assistant_message (2–3 sentences max) "
            "that reflects the purchase recommendation and shopping confidence in the brief."
        ),
    )
