"""Detect in-progress shopping recommendations across multi-turn conversations."""

from __future__ import annotations

from app.ai.recommendation.outfit_request_state import OutfitRequestStateMachine
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry


def last_assistant_asked_shopping_clarification(
    history: list[ConversationHistoryEntry],
) -> bool:
    """Return True when Adèle's latest turn asked a shopping clarification."""
    for entry in reversed(history):
        if entry.role == "assistant":
            if not OutfitRequestStateMachine._is_clarification_question(entry.content):
                return False
            content = entry.content.lower()
            return any(
                token in content
                for token in (
                    "looking for",
                    "hoping to find",
                    "shopping for",
                    "piece",
                    "wardrobe gap",
                )
            )
        if entry.role == "user":
            break
    return False


def should_continue_shopping_recommendation(
    *,
    message: str,
    history: list[ConversationHistoryEntry],
) -> bool:
    """Return True when a follow-up should stay on the shopping pipeline."""
    from app.ai.recommendation.outfit_request_state import (
        is_competing_intent_message,
        is_general_chat_message,
    )

    if not last_assistant_asked_shopping_clarification(history):
        return False
    normalized = message.strip()
    if not normalized or is_general_chat_message(normalized):
        return False
    if is_competing_intent_message(normalized):
        return False
    return True
