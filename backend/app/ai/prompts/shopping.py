"""Shopping recommendation prompt template."""

from app.ai.prompts.base import PromptTemplate
from app.ai.prompts.system import GLOBAL_REQUIRED_CONTEXT, SHOPPING_JSON_CONTRACT
from app.ai.schemas.intent import AdelleIntent


def build_shopping_prompt_template() -> PromptTemplate:
    """Build the shopping recommendation prompt template."""
    return PromptTemplate(
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        task_description=(
            "Recommend thoughtful purchases that improve wardrobe balance and outfit versatility."
        ),
        required_context=GLOBAL_REQUIRED_CONTEXT,
        json_output_contract=SHOPPING_JSON_CONTRACT,
        intent_rules=(
            "Every shopping recommendation must be justified by wardrobe analysis.",
            "assistant_message: one verdict and one short reason — conversational, not a sales pitch.",
            "Do not recommend items the user already owns in similar quantity unless replacing a clear gap.",
        ),
        task_instructions=(
            "Review category balance, color distribution, and outfit coverage. "
            "Suggest the highest-impact purchase in one short editorial sentence."
        ),
    )
