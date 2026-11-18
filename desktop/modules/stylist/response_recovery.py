"""Poll for Adèle responses that complete after a desktop HTTP timeout."""

from __future__ import annotations

from typing import Any

RECOVERY_POLL_INTERVAL_MS = 5_000
RECOVERY_MAX_POLLS = 48


def server_message_count(messages: list[dict[str, Any]]) -> int:
    """Return the number of persisted conversation messages."""
    return len(messages)


def find_completed_exchange(
    messages: list[dict[str, Any]],
    *,
    sent_content: str,
    baseline_message_count: int,
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Return the user/assistant pair when the backend finished after a client timeout."""
    normalized_sent = sent_content.strip()
    if not normalized_sent:
        return None
    if len(messages) <= baseline_message_count:
        return None

    new_messages = messages[baseline_message_count:]
    for index, message in enumerate(new_messages):
        if str(message.get("role")) != "user":
            continue
        if str(message.get("content") or "").strip() != normalized_sent:
            continue
        if index + 1 >= len(new_messages):
            return None
        assistant = new_messages[index + 1]
        if str(assistant.get("role")) != "assistant":
            return None
        if not str(assistant.get("content") or "").strip():
            return None
        return message, assistant
    return None
