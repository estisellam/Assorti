"""Tests for outfit retry after graceful AI failures."""

from app.ai.recommendation.outfit_request_state import OutfitRequestState, OutfitRequestStateMachine
from app.ai.recommendation.outfit_retry import (
    SESSION_KEY,
    apply_session_retry_to_payload,
    is_outfit_retry_message,
    outfit_state_to_session_payload,
)
from app.ai.recommendation.pending_outfit_request import should_continue_outfit_building
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry


class TestOutfitRetryDetection:
    """Retry phrases resume outfit generation without repeating clarifications."""

    def test_recognizes_retry_phrases(self) -> None:
        assert is_outfit_retry_message("Try again")
        assert is_outfit_retry_message("Please try again")
        assert is_outfit_retry_message("Retry")
        assert is_outfit_retry_message("Again")

    def test_retry_continues_outfit_pipeline_after_failure(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content="What are we dressing for today?",
            ),
            ConversationHistoryEntry(role="user", content="School"),
            ConversationHistoryEntry(
                role="assistant",
                content="Classic or something bolder?",
            ),
            ConversationHistoryEntry(role="user", content="Bolder and pink"),
            ConversationHistoryEntry(
                role="assistant",
                content=(
                    "I'm so sorry 🤍\n\nI wasn't able to finish putting that outfit together just now.\n\n"
                    "Could you try again in a moment?"
                ),
            ),
        ]
        assert should_continue_outfit_building(message="Try again", history=history)

    def test_retry_restores_saved_payload_fields(self) -> None:
        payload = MessageCreateRequest(content="Try again")
        session_state = {
            SESSION_KEY: {
                "ready_to_generate": True,
                "occasion": "school",
                "style": "bold",
                "constraints": ["pink"],
                "creativity_level": 4,
            }
        }
        restored = apply_session_retry_to_payload(payload, session_state)
        assert restored.requested_occasion == "school"
        assert restored.requested_style == "bold"
        assert restored.creativity_level == 4

    def test_clarification_question_does_not_match_graceful_failure(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content=(
                    "I'm so sorry 🤍\n\nI wasn't able to finish putting that outfit together just now.\n\n"
                    "Could you try again in a moment?"
                ),
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        assert state.pending_field is None
        assert outfit_state_to_session_payload(state)["ready_to_generate"] is True

    def test_merge_outfit_state_with_session_restores_constraints(self) -> None:
        from app.ai.recommendation.outfit_retry import merge_outfit_state_with_session

        state = OutfitRequestState(active=True)
        session_state = {
            SESSION_KEY: {
                "ready_to_generate": True,
                "occasion": "school",
                "style": "bold",
                "constraints": ["pink"],
                "creativity_level": 4,
            }
        }
        merged = merge_outfit_state_with_session(state, session_state)
        assert merged.occasion == "school"
        assert merged.style == "bold"
        assert merged.constraints == ("pink",)
        assert merged.creativity_level == 4
