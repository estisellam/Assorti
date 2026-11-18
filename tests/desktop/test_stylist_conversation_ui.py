"""Desktop conversation UI tests."""

from __future__ import annotations


def test_message_bubble_renders_intro_before_outfit_card() -> None:
    """Short stylist intro appears above the editorial outfit card."""
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")

    from PySide6.QtWidgets import QApplication, QLabel
    from modules.stylist.widgets import ChatMessageRow, GeneratedOutfitCard, MessageBodyLabel, MessageBubble

    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    message = {
        "role": "assistant",
        "content": "I'd go with this look. It's elegant and effortless.",
        "created_at": "2026-07-28T12:00:00",
        "structured_payload": {
            "generated_outfit": {
                "item_ids": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"],
                "overall_score": 0.9,
            }
        },
    }
    items_by_id = {
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa": {
            "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "name": "Navy Blazer",
        }
    }

    row = ChatMessageRow(
        message,
        items_by_id=items_by_id,
        outfits_by_id={},
        media_url_resolver=lambda _path: None,
        media_loader=lambda _url: b"",
        user_avatar=None,
        user_initial="Y",
        animate=False,
    )
    bubble = row.findChild(MessageBubble)
    assert bubble is not None
    layout = bubble.layout()
    assert layout is not None
    card_index = None
    body_index = None
    for index in range(layout.count()):
        widget = layout.itemAt(index).widget()
        if isinstance(widget, GeneratedOutfitCard):
            card_index = index
        if isinstance(widget, MessageBodyLabel):
            body_index = index

    assert card_index is not None
    assert body_index is not None
    assert body_index < card_index
