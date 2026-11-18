"""Subtle luxury toast notifications."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QTimer, Qt, Signal
from PySide6.QtWidgets import QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QWidget


class LuxuryToast(QFrame):
    """Non-intrusive confirmation banner."""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("luxuryToast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(10)
        self._label = QLabel()
        self._label.setObjectName("luxuryToastLabel")
        self._label.setWordWrap(True)
        self._label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self._label)
        self.hide()

        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._fade = QPropertyAnimation(self._effect, b"opacity", self)
        self._fade.setDuration(220)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)
        self._on_click: Callable[[], None] | None = None

    def show_message(
        self,
        message: str,
        *,
        duration_ms: int = 2800,
        on_click: Callable[[], None] | None = None,
    ) -> None:
        """Display a toast message and hide it automatically."""
        self._on_click = on_click
        self._label.setText(message)
        self.adjustSize()
        self.show()
        self.raise_()
        self._hide_timer.stop()
        self._effect.setOpacity(0.0)
        self._fade.stop()
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()
        self._hide_timer.start(duration_ms)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton and self._on_click is not None:
            self._on_click()
            self._hide_timer.stop()
            self._fade_out()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _fade_out(self) -> None:
        self._fade.stop()
        try:
            self._fade.finished.disconnect(self.hide)
        except TypeError:
            pass
        self._fade.setStartValue(self._effect.opacity())
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self.hide)
        self._fade.start()
