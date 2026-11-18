"""Desktop typing indicator tests."""

from __future__ import annotations


def test_thinking_indicator_renders_dots_without_text() -> None:
    """Thinking state shows only the animated typing dots."""
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")

    from PySide6.QtWidgets import QApplication, QLabel
    from modules.stylist.dto import MESSAGE_STATUS_THINKING
    from modules.stylist.widgets import MessageBubble, ThinkingIndicator

    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    bubble = MessageBubble(
        {
            "role": "assistant",
            "content": "",
            "created_at": "2026-07-28T12:00:00",
            "status": MESSAGE_STATUS_THINKING,
        },
        items_by_id={},
        outfits_by_id={},
        media_url_resolver=lambda _path: None,
        media_loader=lambda _url: b"",
    )

    indicators = bubble.findChildren(ThinkingIndicator)
    assert len(indicators) == 1
    indicator = indicators[0]
    assert indicator.findChild(QLabel, "messageAuthor") is None
    assert len(indicator.findChildren(QLabel, "typingDot")) == 3
    assert all(not dot.text() for dot in indicator.findChildren(QLabel, "typingDot"))
