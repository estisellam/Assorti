"""Detect in-progress outfit building across multi-turn conversations."""

from __future__ import annotations

from app.ai.recommendation.outfit_request_state import (
    OutfitRequestState,
    OutfitRequestStateMachine,
    conversation_history_entry_from_message,
    is_competing_intent_message,
    is_general_chat_message,
    is_outfit_confirmation,
)
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry


def has_pending_outfit_request(history: list[ConversationHistoryEntry]) -> bool:
    """Return True when an outfit request is still in progress."""
    state = OutfitRequestStateMachine.build_from_history(history)
    return state.active


def last_assistant_message_was_question(history: list[ConversationHistoryEntry]) -> bool:
    """Return True when Adèle's most recent turn asked a clarification question."""
    for entry in reversed(history):
        if entry.role == "assistant":
            return OutfitRequestStateMachine._is_clarification_question(entry.content)
        if entry.role == "user":
            break
    return False


def should_continue_outfit_building(
    *,
    message: str,
    history: list[ConversationHistoryEntry],
) -> bool:
    """Return True when a non-outfit message should still run the outfit pipeline."""
    return OutfitRequestStateMachine.should_route_to_outfit_pipeline(
        message=message,
        history=history,
    )


__all__ = [
    "OutfitRequestState",
    "OutfitRequestStateMachine",
    "conversation_history_entry_from_message",
    "has_pending_outfit_request",
    "is_competing_intent_message",
    "is_general_chat_message",
    "is_outfit_confirmation",
    "last_assistant_message_was_question",
    "should_continue_outfit_building",
]
