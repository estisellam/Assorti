"""Outfit recommendation prompt template."""

from app.ai.prompts.base import PromptTemplate
from app.ai.prompts.system import GLOBAL_REQUIRED_CONTEXT, OUTFIT_JSON_CONTRACT
from app.ai.schemas.intent import AdelleIntent


def build_outfit_prompt_template() -> PromptTemplate:
    """Build the outfit recommendation prompt template."""
    return PromptTemplate(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        task_description="Write a short stylist caption for a backend-selected outfit.",
        required_context=GLOBAL_REQUIRED_CONTEXT,
        json_output_contract=OUTFIT_JSON_CONTRACT,
        intent_rules=(
            "The backend has already selected the outfit. It is FINAL — write one short caption only.",
            "Address the user's request first (colour, style, or occasion).",
            "Name only garments, colours, or fabrics from selected_outfit_items.",
            "Include one concrete styling reason (silhouette, colour, texture, proportion, or occasion).",
            "When outfit_explanation is present, rewrite its narrative_seeds in Adèle's voice; "
            "do not invent beyond selected_outfit_items and outfit_explanation.",
            "Use wardrobe_notes, goal_notes, and applied_fashion_principles as grounded context when present.",
        ),
        task_instructions=(
            "Write one or two short first-person sentences about the locked outfit only."
        ),
    )
