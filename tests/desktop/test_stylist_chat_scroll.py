"""Regression tests for stylist chat scroll behavior."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget


def _ensure_qt_app() -> QApplication:
    import sys

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def _build_tall_host(*, rows: int) -> QWidget:
    host = QWidget()
    layout = QVBoxLayout(host)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)
    for index in range(rows):
        label = QLabel(f"Message {index}")
        label.setFixedHeight(120)
        layout.addWidget(label)
    layout.addStretch(1)
    return host


def test_chat_scroll_sticks_only_when_at_bottom() -> None:
    """Scrolling up disables auto-scroll; returning to the bottom re-enables it."""
    _ensure_qt_app()
    from modules.stylist.chat_scroll import ChatScrollArea

    scroll = ChatScrollArea()
    scroll.resize(420, 320)
    scroll.setWidget(_build_tall_host(rows=18))
    scroll.show()

    scroll.scroll_to_bottom(animated=False)
    assert scroll.stick_to_bottom is True

    bar = scroll.verticalScrollBar()
    bar.setValue(0)
    QApplication.processEvents()
    assert scroll.stick_to_bottom is False

    bar.setValue(bar.maximum())
    QApplication.processEvents()
    assert scroll.stick_to_bottom is True


def test_chat_scroll_preserves_reading_position_on_rebuild() -> None:
    """When the reader is mid-thread, rebuilds keep the same distance from bottom."""
    _ensure_qt_app()
    from modules.stylist.chat_scroll import ChatScrollArea

    scroll = ChatScrollArea()
    scroll.resize(420, 320)
    scroll.setWidget(_build_tall_host(rows=18))
    scroll.show()

    scroll.scroll_to_bottom(animated=False)
    bar = scroll.verticalScrollBar()
    bar.setValue(max(0, bar.maximum() // 2))
    QApplication.processEvents()

    was_at_bottom, distance = scroll.capture_scroll_anchor()
    assert was_at_bottom is False
    assert distance > scroll.BOTTOM_THRESHOLD_PX

    scroll.setWidget(_build_tall_host(rows=22))
    scroll.restore_after_content_change(
        was_at_bottom=was_at_bottom,
        distance_from_bottom=distance,
        animated=False,
    )
    QApplication.processEvents()

    assert scroll.stick_to_bottom is False
    assert abs(scroll.distance_from_bottom() - distance) <= 4


def test_chat_scroll_animates_to_bottom_when_pinned() -> None:
    """Pinned readers receive a smooth scroll toward the latest message."""
    _ensure_qt_app()
    from modules.stylist.chat_scroll import ChatScrollArea

    scroll = ChatScrollArea()
    scroll.resize(420, 320)
    scroll.setWidget(_build_tall_host(rows=12))
    scroll.show()

    scroll.scroll_to_bottom(animated=False)
    bar = scroll.verticalScrollBar()
    start_max = bar.maximum()
    bar.setValue(max(0, start_max - 180))
    QApplication.processEvents()

    scroll.setWidget(_build_tall_host(rows=16))
    scroll.restore_after_content_change(
        was_at_bottom=True,
        distance_from_bottom=0,
        animated=True,
    )
    QApplication.processEvents()

    assert scroll._scroll_animation is not None
    scroll._scroll_animation.stop()
    assert scroll.stick_to_bottom is True
