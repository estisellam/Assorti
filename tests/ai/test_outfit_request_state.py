"""Tests for the outfit conversation state machine."""

from uuid import uuid4

from app.ai.recommendation.outfit_request_state import (
    OutfitRequestStateMachine,
    extract_color_constraints,
    is_general_chat_message,
)
from app.ai.recommendation.pending_outfit_request import should_continue_outfit_building
from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import (
    ConversationHistoryEntry,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeSummary,
)


class TestGeneralChatDetection:
    """Greetings stay general unless a clarification is actively pending."""

    def test_recognizes_greetings(self) -> None:
        assert is_general_chat_message("Hi")
        assert is_general_chat_message("Hello!")
        assert is_general_chat_message("Good morning")
        assert is_general_chat_message("How are you?")
        assert is_general_chat_message("Thanks")

    def test_greeting_does_not_continue_outfit_flow(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content="What are we dressing for today?",
            ),
        ]
        assert not should_continue_outfit_building(message="Hi", history=history)

    def test_greeting_after_completed_outfit_stays_general(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
            ),
        ]
        assert not should_continue_outfit_building(message="Hello", history=history)

    def test_refinement_after_completed_outfit_routes_to_pipeline(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit for work"),
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
                generated_outfit_item_ids=[uuid4(), uuid4(), uuid4()],
            ),
        ]
        assert should_continue_outfit_building(
            message="Show me another option.",
            history=history,
        )


class TestOutfitRequestStateMachine:
    """Pending questions and short follow-up answers."""

    def test_wedding_answer_fills_occasion(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content="What are we dressing for today?",
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        assert state.active is True
        assert state.pending_field == "occasion"

        updated = OutfitRequestStateMachine.apply_current_message(state, "Wedding.")
        assert updated.occasion == "wedding"
        assert updated.pending_field is None

    def test_short_style_answer_fills_style(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What are we dressing for?"),
            ConversationHistoryEntry(role="user", content="Work"),
            ConversationHistoryEntry(
                role="assistant",
                content="Classic or something a little bolder?",
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        assert state.occasion == "work"
        assert state.pending_field == "boldness"

        updated = OutfitRequestStateMachine.apply_current_message(state, "Quiet luxury")
        assert updated.style == "quiet_luxury"

    def test_very_bold_answer_sets_creativity_level(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What are we dressing for?"),
            ConversationHistoryEntry(role="user", content="Wedding"),
            ConversationHistoryEntry(
                role="assistant",
                content="Classic or something a little bolder?",
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        updated = OutfitRequestStateMachine.apply_current_message(state, "Very bold")
        assert updated.creativity_level == 5
        assert updated.style == "bold"

    def test_outfit_generation_clears_state(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What occasion?"),
            ConversationHistoryEntry(role="user", content="Dinner"),
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        assert state.active is False
        assert state.occasion is None

    def test_readiness_uses_pending_wedding_answer(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content="What are we dressing for today?",
            ),
        ]
        wardrobe_context = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            conversation_history=history,
        )
        result = evaluator.evaluate(
            message="Wedding",
            payload=MessageCreateRequest(content="Wedding"),
            wardrobe_context=wardrobe_context,
        )
        assert result.is_ready is False
        assert result.occasion == "wedding"
        assert result.missing_fields == ("boldness",)

    def test_does_not_reask_collected_occasion(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What are we dressing for?"),
            ConversationHistoryEntry(role="user", content="Wedding"),
            ConversationHistoryEntry(
                role="assistant",
                content="Classic or something a little bolder?",
            ),
            ConversationHistoryEntry(role="user", content="Old money"),
        ]
        wardrobe_context = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            conversation_history=history,
        )
        result = evaluator.evaluate(
            message="Yes, give me the look",
            payload=MessageCreateRequest(content="Yes, give me the look"),
            wardrobe_context=wardrobe_context,
        )
        assert result.is_ready is True
        assert result.occasion == "wedding"
        assert result.style == "old_money"
        assert "occasion" not in result.missing_fields

    def test_yes_does_not_become_occasion(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content="What are we dressing for today?",
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        updated = OutfitRequestStateMachine.apply_current_message(state, "Yes")
        assert updated.occasion is None
        assert updated.pending_field is None

    def test_thanks_with_refinement_is_not_general_chat(self) -> None:
        from app.ai.recommendation.outfit_request_state import is_general_chat_message

        assert not is_general_chat_message("Thanks, make it bolder")

    def test_outfit_for_work_skips_style_clarification(self) -> None:
        history: list[ConversationHistoryEntry] = []
        wardrobe_context = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            conversation_history=history,
        )
        result = OutfitReadinessEvaluator().evaluate(
            message="Build me an outfit for work",
            payload=MessageCreateRequest(content="Build me an outfit for work"),
            wardrobe_context=wardrobe_context,
        )
        assert result.is_ready is True
        assert result.occasion == "work"


class TestColorConstraintExtraction:
    def test_extracts_color_phrase_and_named_color(self) -> None:
        assert extract_color_constraints("Build me an outfit color pink") == ("pink",)

    def test_extracts_hebrew_color(self) -> None:
        assert extract_color_constraints("תבני לי לוק עם הפריט האדום") == ("red",)
