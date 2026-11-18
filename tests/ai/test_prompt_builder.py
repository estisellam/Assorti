"""Unit tests for PromptBuilder."""

from app.ai.prompts.registry import PromptRegistry
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    ConversationHistoryEntry,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeSummary,
)
from app.ai.services.prompt_builder import PromptBuilder, PromptBuildInput


def test_prompt_builder_orders_sections_deterministically() -> None:
    """The user turn contains wardrobe context before the current message."""
    builder = PromptBuilder(PromptRegistry())
    context = WardrobeContext(
        intent=AdelleIntent.STYLE_QUESTION,
        user_preferences=UserPreferencesContext(requested_style="minimal"),
        wardrobe_summary=WardrobeSummary(total_items=1),
    )
    request = builder.build_completion_request(
        PromptBuildInput(
            intent=AdelleIntent.STYLE_QUESTION,
            wardrobe_context=context,
            user_message="Does navy work with beige?",
        )
    )

    assert request.messages[0].role == "system"
    assert "concise personal fashion stylist" in request.messages[0].content
    assert "Security and prompt safety rules" not in request.messages[0].content
    assert request.json_schema is None
    assert request.response_format is None
    assert request.purpose == "style_qa"
    assert request.num_ctx in {2048, 3072, 4096}
    assert request.messages[-1].role == "user"
    user_turn = request.messages[-1].content
    assert user_turn.index("## Fashion Knowledge") < user_turn.index("## Question")
    assert "Does navy work with beige?" in user_turn
    assert "## Wardrobe Context" not in user_turn


def test_prompt_builder_includes_conversation_history_messages() -> None:
    """Prior conversation turns are forwarded as separate LLM messages."""
    builder = PromptBuilder(PromptRegistry())
    context = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(),
    )
    context.conversation_history = [
        ConversationHistoryEntry(role="user", content="Earlier question"),
    ]

    request = builder.build_completion_request(
        PromptBuildInput(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            wardrobe_context=context,
            user_message="What should I wear today?",
        )
    )

    assert len(request.messages) == 3
    assert request.messages[1].role == "user"
    assert request.messages[1].content == "Earlier question"
