"""Unit tests for the Adèle prompt registry."""

import pytest

from app.ai.prompts.registry import PromptRegistry, UnknownAdelleIntentError
from app.ai.schemas.intent import AdelleIntent


@pytest.fixture()
def registry() -> PromptRegistry:
    """Provide the default prompt registry."""
    return PromptRegistry()


def test_registry_contains_all_supported_intents(registry: PromptRegistry) -> None:
    """Every Adelle intent must map to a dedicated prompt template."""
    supported = set(registry.supported_intents())

    assert supported == set(AdelleIntent)


def test_get_template_returns_intent_specific_prompt(registry: PromptRegistry) -> None:
    """Prompt templates are retrieved by intent without using a generic fallback."""
    outfit_template = registry.get_template(AdelleIntent.OUTFIT_RECOMMENDATION)
    analysis_template = registry.get_template(AdelleIntent.WARDROBE_ANALYSIS)

    assert outfit_template.intent == AdelleIntent.OUTFIT_RECOMMENDATION
    assert analysis_template.intent == AdelleIntent.WARDROBE_ANALYSIS
    assert outfit_template.task_description != analysis_template.task_description


def test_build_system_message_includes_persona_and_task_prompt(
    registry: PromptRegistry,
) -> None:
    """System message assembly combines persona, safety rules, and task prompt."""
    system_message = registry.build_system_message(AdelleIntent.OUTFIT_RECOMMENDATION)

    assert "Adèle" in system_message
    assert "Security and prompt safety rules" in system_message
    assert "Active intent: outfit_recommendation" in system_message
    assert "Expected JSON response format" in system_message
    assert "recommended_item_ids" in system_message


def test_build_system_message_uses_product_english_for_legacy_hebrew_locale(
    registry: PromptRegistry,
) -> None:
    """Legacy locale preferences cannot override the current product language."""
    system_message = registry.build_system_message(
        AdelleIntent.OUTFIT_RECOMMENDATION,
        locale="he",
    )

    assert "in English only" in system_message
    assert "Do not write assistant_message in English" not in system_message
    assert "entirely in Hebrew" not in system_message


def test_each_template_declares_json_contract(registry: PromptRegistry) -> None:
    """Every prompt template documents the expected JSON response shape."""
    for intent in AdelleIntent:
        template = registry.get_template(intent)
        rendered = template.build_task_prompt()

        assert "assistant_message" in template.json_output_contract
        assert "assistant_message" in rendered
        assert template.task_description
        assert template.required_context
        assert template.intent_rules


def test_unknown_intent_lookup_raises() -> None:
    """Registry lookups fail clearly for unsupported intents."""
    empty_registry = PromptRegistry(templates={})

    with pytest.raises(UnknownAdelleIntentError):
        empty_registry.get_template(AdelleIntent.STYLE_QUESTION)


def test_prompt_selection_matches_detected_intent(registry: PromptRegistry) -> None:
    """Detected intents map to distinct prompt templates."""
    selected = {
        intent: registry.get_template(intent).task_description
        for intent in AdelleIntent
    }

    assert len(set(selected.values())) == len(AdelleIntent)
