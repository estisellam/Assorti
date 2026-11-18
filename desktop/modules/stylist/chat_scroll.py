"""Smart scroll behavior for the stylist conversation pane."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QScrollArea, QWidget


class ChatScrollArea(QScrollArea):
    """Scroll area that sticks to the bottom only while the reader is already there."""

    BOTTOM_THRESHOLD_PX = 48
    SCROLL_ANIMATION_MS = 220

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._stick_to_bottom = True
        self._programmatic_scroll = False
        self._scroll_animation: QPropertyAnimation | None = None

        self.setWidgetResizable(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        bar = self.verticalScrollBar()
        bar.setSingleStep(24)
        bar.valueChanged.connect(self._on_value_changed)

    @property
    def stick_to_bottom(self) -> bool:
        return self._stick_to_bottom

    def enable_stick_to_bottom(self) -> None:
        """Resume auto-scroll — used when the user sends a message or opens a thread."""
        self._stick_to_bottom = True

    def distance_from_bottom(self) -> int:
        bar = self.verticalScrollBar()
        return max(0, bar.maximum() - bar.value())

    def is_at_bottom(self) -> bool:
        return self.distance_from_bottom() <= self.BOTTOM_THRESHOLD_PX

    def capture_scroll_anchor(self) -> tuple[bool, int]:
        """Return ``(was_at_bottom, distance_from_bottom)`` before content changes."""
        return self.is_at_bottom(), self.distance_from_bottom()

    def restore_after_content_change(
        self,
        *,
        was_at_bottom: bool,
        distance_from_bottom: int,
        animated: bool = True,
    ) -> None:
        """Reconcile scroll position after the message list is rebuilt."""
        def apply() -> None:
            if was_at_bottom or self._stick_to_bottom:
                self._stick_to_bottom = True
                self.scroll_to_bottom(animated=animated)
                return

            bar = self.verticalScrollBar()
            target = max(0, bar.maximum() - distance_from_bottom)
            self._set_scroll_value(target)

        QTimer.singleShot(0, apply)

    def scroll_to_bottom(self, *, animated: bool = True) -> None:
        bar = self.verticalScrollBar()
        target = bar.maximum()
        if target <= 0:
            return

        current = bar.value()
        if abs(current - target) <= 2:
            self._set_scroll_value(target)
            return

        if not animated:
            self._set_scroll_value(target)
            return

        if self._scroll_animation is not None:
            self._scroll_animation.stop()

        animation = QPropertyAnimation(bar, b"value", self)
        animation.setDuration(self.SCROLL_ANIMATION_MS)
        animation.setStartValue(current)
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._programmatic_scroll = True
        animation.finished.connect(self._on_programmatic_scroll_finished)
        self._scroll_animation = animation
        animation.start()

    def _set_scroll_value(self, value: int) -> None:
        self._programmatic_scroll = True
        self.verticalScrollBar().setValue(value)
        self._programmatic_scroll = False

    def _on_programmatic_scroll_finished(self) -> None:
        self._programmatic_scroll = False
        self._scroll_animation = None

    def _on_value_changed(self, _value: int) -> None:
        if self._programmatic_scroll:
            return
        self._stick_to_bottom = self.is_at_bottom()

    def wheelEvent(self, event: QWheelEvent) -> None:  # type: ignore[override]
        if self._scroll_animation is not None:
            self._scroll_animation.stop()
            self._scroll_animation = None
            self._programmatic_scroll = False
        super().wheelEvent(event)
