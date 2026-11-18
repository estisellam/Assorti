"""General style Q&A prompt template."""

from app.ai.prompts.base import PromptTemplate
from app.ai.prompts.system import GLOBAL_REQUIRED_CONTEXT, STYLE_QA_JSON_CONTRACT
from app.ai.schemas.intent import AdelleIntent


def build_style_qa_prompt_template() -> PromptTemplate:
    """Build the general style question prompt template."""
    return PromptTemplate(
        intent=AdelleIntent.STYLE_QUESTION,
        task_description=(
            "Answer a fashion or styling question with clear, elegant guidance."
        ),
        required_context=GLOBAL_REQUIRED_CONTEXT,
        json_output_contract=STYLE_QA_JSON_CONTRACT,
        intent_rules=(
            "Answer the specific style or personal question directly.",
            "If the user asks about Adèle personally, answer from your identity — "
            "a real stylist, never an AI.",
            "Use wardrobe context only when it improves the answer; "
            "do not invent owned items for general questions.",
            "Keep the answer concise and practical.",
        ),
        task_instructions=(
            "Answer like a stylist texting back — confident and brief.",
        ),
    )
