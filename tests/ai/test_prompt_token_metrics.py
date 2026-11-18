"""Unit tests for main LLM prompt token instrumentation."""

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeSummary,
)
from app.ai.services.prompt_token_metrics import estimate_tokens, measure_prompt_tokens


def test_estimate_tokens_empty() -> None:
    assert estimate_tokens("") == 0


def test_estimate_tokens_scales_with_length() -> None:
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("a" * 40) == 10


def test_measure_prompt_tokens_reports_sections() -> None:
    context = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=2),
    )
    breakdown = measure_prompt_tokens(
        system_content="You are Adèle." * 20,
        wardrobe_context=context,
        user_message="Build me a casual weekend outfit.",
        retrieved_documents=(),
        stylist_brief=None,
        few_shot_examples=(),
        compact_mode=True,
    )
    assert breakdown.system_prompt_tokens > 0
    assert breakdown.user_message_tokens > 0
    assert breakdown.total_input_tokens >= breakdown.system_prompt_tokens
    assert breakdown.output_tokens == 0
    with_output = breakdown.with_output('{"assistant_message":"ok"}')
    assert with_output.output_tokens > 0
