"""Tests for post-timeout stylist response recovery."""

from modules.stylist.response_recovery import find_completed_exchange


def test_find_completed_exchange_detects_new_user_and_assistant_pair() -> None:
    messages = [
        {"id": "1", "role": "user", "content": "Hello"},
        {"id": "2", "role": "assistant", "content": "Hi there"},
    ]
    exchange = find_completed_exchange(
        messages,
        sent_content="Build me a pink outfit.",
        baseline_message_count=2,
    )
    assert exchange is None

    messages.extend(
        [
            {"id": "3", "role": "user", "content": "Build me a pink outfit."},
            {"id": "4", "role": "assistant", "content": "Here is a polished pink look."},
        ]
    )
    exchange = find_completed_exchange(
        messages,
        sent_content="Build me a pink outfit.",
        baseline_message_count=2,
    )
    assert exchange is not None
    user_message, assistant_message = exchange
    assert user_message["id"] == "3"
    assert assistant_message["id"] == "4"


def test_find_completed_exchange_ignores_unmatched_user_message() -> None:
    messages = [
        {"id": "1", "role": "user", "content": "Other request"},
        {"id": "2", "role": "assistant", "content": "Done"},
    ]
    exchange = find_completed_exchange(
        messages,
        sent_content="Build me a pink outfit.",
        baseline_message_count=0,
    )
    assert exchange is None
