"""Prompt template registry for Adèle intents."""

from app.ai.prompts.base import PromptTemplate
from app.ai.language_policy import PRODUCT_LANGUAGE_RULE
from app.ai.prompts.item_evaluation import build_item_evaluation_prompt_template
from app.ai.prompts.outfit import build_outfit_prompt_template
from app.ai.prompts.shopping import build_shopping_prompt_template
from app.ai.prompts.style_qa import build_style_qa_prompt_template
from app.ai.prompts.system import ADELE_SYSTEM_PERSONA, GLOBAL_JSON_RULES
from app.ai.prompts.wardrobe_analysis import build_wardrobe_analysis_prompt_template
from app.ai.security.prompt_safety import build_prompt_safety_instructions
from app.ai.schemas.intent import AdelleIntent


def _response_language_block(locale: str | None, intent: AdelleIntent | None = None) -> str:
    """Current product policy; locale parameter retained for future localization."""
    return PRODUCT_LANGUAGE_RULE + " A clarifying question without item IDs is valid.\n\n"



class UnknownAdelleIntentError(KeyError):
    """Raised when no prompt template exists for an intent."""


class PromptRegistry:
    """Maps each Adelle intent to a dedicated prompt template."""

    def __init__(self, templates: dict[AdelleIntent, PromptTemplate] | None = None) -> None:
        if templates is None:
            self._templates = self._default_templates()
        else:
            self._templates = templates

    def get_template(self, intent: AdelleIntent) -> PromptTemplate:
        """Return the prompt template for an intent."""
        try:
            return self._templates[intent]
        except KeyError as exc:
            raise UnknownAdelleIntentError(str(intent)) from exc

    def get_system_persona(self) -> str:
        """Return Adèle's permanent persona prompt."""
        return ADELE_SYSTEM_PERSONA

    def build_system_message(self, intent: AdelleIntent, *, locale: str | None = None) -> str:
        """Combine persona, safety rules, and intent-specific instructions."""
        template = self.get_template(intent)
        language_block = _response_language_block(locale, intent)
        return (
            f"{language_block}"
            f"{self.get_system_persona()}\n\n"
            f"{build_prompt_safety_instructions()}\n\n"
            f"Global response rules:\n"
            f"{chr(10).join(f'- {rule}' for rule in GLOBAL_JSON_RULES)}\n\n"
            f"Active intent: {intent.value}\n\n"
            f"{template.build_task_prompt()}"
        )

    def supported_intents(self) -> tuple[AdelleIntent, ...]:
        """Return all intents registered in the prompt registry."""
        return tuple(self._templates.keys())

    @classmethod
    def _default_templates(cls) -> dict[AdelleIntent, PromptTemplate]:
        templates = {
            AdelleIntent.OUTFIT_RECOMMENDATION: build_outfit_prompt_template(),
            AdelleIntent.WARDROBE_ANALYSIS: build_wardrobe_analysis_prompt_template(),
            AdelleIntent.SHOPPING_RECOMMENDATION: build_shopping_prompt_template(),
            AdelleIntent.ITEM_EVALUATION: build_item_evaluation_prompt_template(),
            AdelleIntent.STYLE_QUESTION: build_style_qa_prompt_template(),
        }
        cls._validate_templates(templates)
        return templates

    @staticmethod
    def _validate_templates(templates: dict[AdelleIntent, PromptTemplate]) -> None:
        missing_intents = set(AdelleIntent) - set(templates.keys())
        if missing_intents:
            missing = ", ".join(sorted(intent.value for intent in missing_intents))
            raise ValueError(f"Missing prompt templates for intents: {missing}")

        for intent, template in templates.items():
            if template.intent != intent:
                raise ValueError(
                    f"Prompt template intent mismatch: expected {intent}, got {template.intent}"
                )
