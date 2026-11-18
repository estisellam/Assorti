"""Desktop stylist module tests."""

from __future__ import annotations

from unittest.mock import Mock

import pytest

from modules.stylist.dto import StylistViewState
from modules.stylist.model import StylistModel
from modules.stylist.presenter import StylistPresenter
from modules.stylist.quick_actions import QUICK_ACTIONS


class _FakeSession:
    access_token = "token-123"


def test_stylist_model_send_message_builds_payload() -> None:
    """Send message includes explicit intent and request modifiers."""
    api_client = Mock()
    api_client.post.return_value = {"assistant_message": {"content": "Hello"}}
    model = StylistModel(api_client, _FakeSession())  # type: ignore[arg-type]

    model.send_message(
        "conversation-id",
        content="Suggest an outfit",
        explicit_intent="outfit_recommendation",
        requested_occasion="work",
        requested_season="summer",
    )

    api_client.post.assert_called_once()
    args, kwargs = api_client.post.call_args
    assert args[0] == "/conversations/conversation-id/messages"
    assert args[1]["content"] == "Suggest an outfit"
    assert args[1]["explicit_intent"] == "outfit_recommendation"
    assert args[1]["requested_occasion"] == "work"
    assert args[1]["requested_season"] == "summer"
    assert kwargs["timeout"] == 120.0


def test_stylist_model_stream_message_uses_sse_endpoint() -> None:
    """Streaming send uses the chat/stream SSE path."""
    api_client = Mock()
    api_client.stream_sse.return_value = iter(
        [{"kind": "token", "data": {"text": "Hi"}}, {"kind": "done", "data": {"ok": True}}]
    )
    model = StylistModel(api_client, _FakeSession())  # type: ignore[arg-type]

    events = list(
        model.stream_message(
            "conversation-id",
            content="Suggest an outfit",
            explicit_intent="outfit_recommendation",
        )
    )

    api_client.stream_sse.assert_called_once()
    args, kwargs = api_client.stream_sse.call_args
    assert args[0] == "/conversations/conversation-id/chat/stream"
    assert args[1]["content"] == "Suggest an outfit"
    assert kwargs["timeout"] == 120.0
    assert events[0]["kind"] == "token"


def test_iter_sse_events_parses_token_and_done_frames() -> None:
    """Desktop SSE parser reads event/data pairs from the stream."""
    from core.api_client import iter_sse_events

    frames = [
        "event: token",
        'data: {"text": "Hi"}',
        "",
        "event: done",
        'data: {"assistant_message": {"content": "Hi"}}',
        "",
    ]
    events = list(iter_sse_events(iter(frames)))
    assert events[0] == {"kind": "token", "data": {"text": "Hi"}}
    assert events[1]["kind"] == "done"


def test_map_conversations_sorts_by_updated_at() -> None:
    """Conversation summaries are sorted newest first."""
    presenter = StylistPresenter.__new__(StylistPresenter)
    presenter._state = StylistViewState()
    mapped = presenter._map_conversations(
        {
            "items": [
                {
                    "id": "1",
                    "title": "Older",
                    "message_count": 1,
                    "updated_at": "2026-01-01T10:00:00",
                },
                {
                    "id": "2",
                    "title": "Newer",
                    "message_count": 3,
                    "updated_at": "2026-02-01T10:00:00",
                },
            ]
        }
    )
    assert mapped[0].id == "2"
    assert mapped[0].title == "Newer"


def test_stream_worker_falls_back_when_sse_unavailable(qapp) -> None:
    """If the stream endpoint is missing, the worker uses send_message."""
    from core.api_client import ApiClientError
    from modules.stylist.worker import StreamTaskWorker

    finished: list[object] = []
    failed: list[str] = []

    def stream_operation():
        raise ApiClientError("Not Found")

    worker = StreamTaskWorker(stream_operation, lambda: {"ok": True})
    worker.finished.connect(finished.append)
    worker.failed.connect(failed.append)
    worker.run()
    qapp.processEvents()

    assert finished == [{"ok": True}]
    assert failed == []


def test_stream_worker_does_not_fallback_after_partial_stream(qapp) -> None:
    """A stream that starts then fails must not double-post via send_message."""
    from core.api_client import ApiClientError
    from modules.stylist.worker import StreamTaskWorker

    finished: list[object] = []
    failed: list[str] = []
    fallback_calls = 0

    def stream_operation():
        yield {"kind": "token", "data": {"text": "Hi"}}
        raise ApiClientError("stream closed")

    def fallback_operation():
        nonlocal fallback_calls
        fallback_calls += 1
        return {"ok": True}

    worker = StreamTaskWorker(stream_operation, fallback_operation)
    worker.finished.connect(finished.append)
    worker.failed.connect(failed.append)
    worker.run()
    qapp.processEvents()

    assert fallback_calls == 0
    assert finished == []
    assert failed
    assert "stream closed" in failed[0]


def test_quick_actions_cover_required_intents() -> None:
    """Premium quick actions map to explicit backend intents."""
    intents = {action.explicit_intent for action in QUICK_ACTIONS}
    assert "outfit_recommendation" in intents
    assert "shopping_recommendation" in intents
    assert "wardrobe_analysis" in intents
    assert "item_evaluation" in intents
