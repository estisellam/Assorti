"""Phase 0 desktop foundation tests."""

from __future__ import annotations

from unittest.mock import Mock

from modules.stylist.dto import (
    MESSAGE_STATUS_COMPLETE,
    MESSAGE_STATUS_STREAMING,
    MESSAGE_STATUS_THINKING,
    MessageState,
    StylistViewState,
)
from modules.stylist.model import StylistModel
from modules.stylist.presenter import StylistPresenter


class _FakeSession:
    access_token = "token-123"


def test_stylist_model_preloads_media_into_cache() -> None:
    """Media preload stores bytes for later card rendering."""
    api_client = Mock()
    api_client.media_url = Mock(side_effect=lambda path: f"http://example.test/{path}")
    api_client.get_bytes = Mock(return_value=b"image-bytes")
    model = StylistModel(api_client, _FakeSession())  # type: ignore[arg-type]

    model.preload_media(["items/shirt.png"])

    api_client.get_bytes.assert_called_once_with("http://example.test/items/shirt.png")
    assert model.load_media("http://example.test/items/shirt.png") == b"image-bytes"
    api_client.get_bytes.assert_called_once()


def test_handle_message_sent_replaces_optimistic_user_bubble() -> None:
    """Successful sends replace the optimistic user bubble instead of duplicating it."""
    presenter = StylistPresenter.__new__(StylistPresenter)
    presenter._recovery_timer = Mock()
    presenter._view_is_alive = Mock(return_value=True)
    presenter.bootstrap = Mock()
    presenter._state = StylistViewState(
        messages=[
            MessageState(
                id="local-user-0",
                role="user",
                content="Help me shop smarter",
                created_at="",
            ),
            MessageState(
                id="thinking",
                role="assistant",
                content="",
                created_at="",
                status=MESSAGE_STATUS_THINKING,
            ),
        ]
    )

    presenter._handle_message_sent(
        {
            "user_message": {
                "id": "user-1",
                "content": "Help me shop smarter",
                "created_at": "2026-07-28T12:00:00",
            },
            "assistant_message": {
                "id": "assistant-1",
                "content": "Start with a neutral trench.",
                "created_at": "2026-07-28T12:00:05",
                "structured_payload": None,
            },
            "structured_response": {},
        }
    )

    assert [message.id for message in presenter._state.messages] == ["user-1", "assistant-1"]
    assert presenter._state.messages[0].status == MESSAGE_STATUS_COMPLETE
    assert presenter._state.is_sending is False


def test_handle_stream_token_promotes_thinking_bubble() -> None:
    """SSE tokens replace the thinking indicator with progressive caption text."""
    presenter = StylistPresenter.__new__(StylistPresenter)
    presenter._view_is_alive = Mock(return_value=True)
    presenter.view = Mock()
    presenter._state = StylistViewState(
        messages=[
            MessageState(
                id="thinking",
                role="assistant",
                content="",
                created_at="",
                status=MESSAGE_STATUS_THINKING,
            )
        ]
    )

    presenter._handle_stream_token("I'd go with")
    presenter._handle_stream_token(" this look.")

    streaming = presenter._state.messages[0]
    assert streaming.id == "streaming"
    assert streaming.status == MESSAGE_STATUS_STREAMING
    assert streaming.content == "I'd go with this look."
    assert presenter.view.update_streaming_assistant_message.call_count == 2
    presenter.view.update_streaming_assistant_message.assert_called_with(
        "I'd go with this look."
    )
