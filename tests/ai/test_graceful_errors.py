"""Tests for Adèle graceful error messaging."""

import re

import pytest

from app.ai.gateway.exceptions import LLMConnectionError, LLMTimeoutError
from app.ai.persona.graceful_errors import (
    GRACEFUL_CONNECTION_MESSAGES,
    GRACEFUL_GENERIC_MESSAGES,
    GRACEFUL_OUTFIT_FAILURE_MESSAGES,
    GRACEFUL_RESPONSE_MESSAGES,
    GRACEFUL_TIMEOUT_MESSAGES,
    collect_used_graceful_phrases,
    graceful_error_message,
    graceful_error_message_from_text,
    graceful_outfit_failure_message,
    is_technical_error_message,
)
from app.ai.persona.graceful_failure_phrases import GRACEFUL_FAILURE_PHRASES
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry
from app.core.exceptions import InvalidAIResponseError

_BANNED_TERM_PATTERN = re.compile(
    r"""
    \bai\b|
    \bmodel\b|
    \bserver\b|
    \bbackend\b|
    \btimeout\b|
    \bhttp\b|
    \bconnection\b|
    \bjson\b|
    \bexception\b|
    \bparsing\b|
    \bollama\b|
    \bnetwork\b|
    \bapi\b|
    \bllm\b|
    \bstack\s*trace\b|
    \btraceback\b
    """,
    re.I | re.X,
)


class TestGracefulErrorMessages:
    def test_phrase_library_has_varied_in_character_copy(self) -> None:
        assert len(GRACEFUL_FAILURE_PHRASES) >= 15
        assert len(set(GRACEFUL_FAILURE_PHRASES)) == len(GRACEFUL_FAILURE_PHRASES)

    def test_timeout_message_is_in_character(self) -> None:
        message = graceful_error_message(
            seed="conv-1",
            exc=LLMTimeoutError(),
        )
        assert "🤍" in message
        assert "timeout" not in message.lower()
        assert "ollama" not in message.lower()
        assert "sorry" not in message.lower()

    def test_connection_message_is_in_character(self) -> None:
        message = graceful_error_message(
            seed="conv-2",
            exc=LLMConnectionError(),
        )
        assert "timeout" not in message.lower()
        assert "502" not in message

    def test_invalid_json_message_is_in_character(self) -> None:
        message = graceful_error_message(
            seed="conv-3",
            exc=InvalidAIResponseError(),
        )
        assert "json" not in message.lower()
        assert "invalid" not in message.lower()

    def test_messages_are_deterministic_for_seed(self) -> None:
        first = graceful_error_message(seed="conv-a", exc=LLMTimeoutError())
        second = graceful_error_message(seed="conv-a", exc=LLMTimeoutError())
        assert first == second

    def test_different_seeds_can_vary_within_category(self) -> None:
        messages = {
            graceful_error_message(seed=f"conv-{index}", exc=LLMTimeoutError())
            for index in range(20)
        }
        assert len(messages) > 1

    def test_outfit_failure_uses_outfit_phrase_pool(self) -> None:
        message = graceful_outfit_failure_message(seed="conv-outfit", exc=LLMTimeoutError())
        assert message in GRACEFUL_OUTFIT_FAILURE_MESSAGES

    def test_hebrew_outfit_failure_is_product_copy(self) -> None:
        from app.ai.persona.graceful_failure_phrases import GRACEFUL_OUTFIT_FAILURE_PRODUCT_HE

        message = graceful_outfit_failure_message(
            seed="conv-he",
            exc=LLMTimeoutError(),
            locale="he",
        )
        assert message == GRACEFUL_OUTFIT_FAILURE_PRODUCT_HE
        assert "Left Bank" not in message
        assert "Seine" not in message

    def test_english_outfit_failure_is_product_copy(self) -> None:
        from app.ai.persona.graceful_failure_phrases import GRACEFUL_OUTFIT_FAILURE_PRODUCT_EN

        message = graceful_outfit_failure_message(
            seed="conv-en",
            exc=LLMTimeoutError(),
            locale="en",
        )
        assert message == GRACEFUL_OUTFIT_FAILURE_PRODUCT_EN
        assert "Left Bank" not in message

    def test_exclude_avoids_recent_graceful_phrases(self) -> None:
        first = graceful_error_message(seed="conv-a", exc=LLMTimeoutError())
        second = graceful_error_message(
            seed="conv-a",
            exc=LLMTimeoutError(),
            exclude=(first,),
        )
        assert second != first

    def test_collect_used_graceful_phrases_from_history(self) -> None:
        phrase = GRACEFUL_FAILURE_PHRASES[0]
        history = [
            ConversationHistoryEntry(role="assistant", content=phrase),
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
        ]
        assert collect_used_graceful_phrases(history) == (phrase,)

    @pytest.mark.parametrize(
        "messages",
        [
            GRACEFUL_TIMEOUT_MESSAGES,
            GRACEFUL_CONNECTION_MESSAGES,
            GRACEFUL_RESPONSE_MESSAGES,
            GRACEFUL_GENERIC_MESSAGES,
            GRACEFUL_OUTFIT_FAILURE_MESSAGES,
        ],
    )
    def test_message_pools_avoid_technical_language(self, messages: tuple[str, ...]) -> None:
        for message in messages:
            assert not _BANNED_TERM_PATTERN.search(message), message

    @pytest.mark.parametrize(
        "technical",
        [
            "Request Timeout",
            "Connection Error",
            "Ollama Error",
            "HTTP 500",
            "HTTP 502",
            "Invalid JSON",
            "LLM_CONNECTION_ERROR",
            "Traceback (most recent call last)",
            "Network error",
            "Parsing error",
        ],
    )
    def test_technical_patterns_are_detected(self, technical: str) -> None:
        assert is_technical_error_message(technical)

    def test_technical_text_is_replaced_with_in_character_message(self) -> None:
        message = graceful_error_message_from_text(
            seed="conv-4",
            message="HTTP 502 Bad Gateway",
        )
        assert "502" not in message
        assert "🤍" in message

    def test_non_technical_text_is_preserved(self) -> None:
        original = "The requested conversation was not found."
        assert graceful_error_message_from_text(seed="conv-5", message=original) == original
