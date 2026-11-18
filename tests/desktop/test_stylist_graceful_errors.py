"""Tests for desktop stylist graceful error sanitization."""

from modules.stylist.graceful_errors import is_technical_error_message, to_friendly_stylist_error


def test_technical_api_error_is_sanitized() -> None:
    message = to_friendly_stylist_error(
        "The request timed out while Adèle was still working on your styling request.",
        seed="conv-1",
    )
    assert "timeout" not in message.lower()
    assert "try again" not in message.lower()
    assert "🤍" in message


def test_backend_error_is_sanitized() -> None:
    message = to_friendly_stylist_error(
        "Unable to connect to the backend API.",
        seed="conv-2",
    )
    assert "backend" not in message.lower()
    assert "api" not in message.lower()


def test_user_facing_message_is_preserved() -> None:
    original = "The requested conversation was not found."
    assert to_friendly_stylist_error(original, seed="conv-3") == original


def test_different_seeds_can_vary_message() -> None:
    messages = {
        to_friendly_stylist_error("Request Timeout", seed=f"conv-{index}")
        for index in range(8)
    }
    assert len(messages) > 1


def test_timeout_recovery_messages_do_not_encourage_resending() -> None:
    from modules.stylist.graceful_errors import (
        recovery_exhausted_message,
        recovery_waiting_message,
    )

    waiting = recovery_waiting_message(seed="conv-timeout")
    exhausted = recovery_exhausted_message(seed="conv-timeout")
    for message in (waiting, exhausted):
        lowered = message.lower()
        assert "try again" not in lowered
        assert "send that again" not in lowered


def test_http_502_is_technical() -> None:
    assert is_technical_error_message("HTTP 502 Bad Gateway")
