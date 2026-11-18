"""Tests for pending outfit conversation routing."""

from app.ai.recommendation.pending_outfit_request import (
    has_pending_outfit_request,
    is_outfit_confirmation,
    should_continue_outfit_building,
)
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry


class TestOutfitConfirmationDetection:
    """Natural confirmation phrases."""

    def test_recognizes_short_confirmations(self) -> None:
        assert is_outfit_confirmation("Yes")
        assert is_outfit_confirmation("Go ahead")
        assert is_outfit_confirmation("Show me")
        assert is_outfit_confirmation("Perfect.")

    def test_recognizes_extended_confirmations(self) -> None:
        assert is_outfit_confirmation("Yes, give me the look")
        assert is_outfit_confirmation("Yes please, show me")
        assert is_outfit_confirmation("Let's do it!")
        assert is_outfit_confirmation("Sounds good")

    def test_rejects_non_confirmations(self) -> None:
        assert not is_outfit_confirmation("Hi")
        assert not is_outfit_confirmation("Build me an outfit")
        assert not is_outfit_confirmation("Maybe later")


class TestPendingOutfitRequest:
    """Conversation memory for outfit building."""

    def test_detects_outfit_request_in_history(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content="What are we dressing for today?",
            ),
        ]
        assert has_pending_outfit_request(history)

    def test_detects_clarification_turn(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Help me get dressed"),
            ConversationHistoryEntry(
                role="assistant",
                content="What vibe are you going for?",
            ),
        ]
        assert has_pending_outfit_request(history)

    def test_confirmation_continues_outfit_building(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What occasion?"),
            ConversationHistoryEntry(role="user", content="Wedding"),
            ConversationHistoryEntry(role="assistant", content="Old money — lovely. What vibe?"),
            ConversationHistoryEntry(role="user", content="Quiet luxury"),
        ]
        assert should_continue_outfit_building(
            message="Yes, give me the look",
            history=history,
        )

    def test_clarification_answer_continues_outfit_building(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What are we dressing for?"),
        ]
        assert should_continue_outfit_building(message="Wedding", history=history)

    def test_unrelated_message_does_not_continue(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What occasion?"),
        ]
        assert not should_continue_outfit_building(
            message="Analyze my wardrobe balance",
            history=history,
        )

    def test_greeting_does_not_continue_outfit_flow(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What occasion?"),
        ]
        assert not should_continue_outfit_building(message="Hi", history=history)
