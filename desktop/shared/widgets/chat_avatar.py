"""Circular chat avatars for messenger-style layouts."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QFrame

from shared.adele_portrait import portrait_pixmap_for_display

_RESOURCES = Path(__file__).resolve().parents[2] / "resources" / "images"
DEFAULT_USER_AVATAR_PATH = _RESOURCES / "women.png"

_CACHED_DEFAULT_USER_PIXMAP: QPixmap | None | bool = False


def _load_pixmap(path: Path) -> QPixmap | None:
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    return pixmap


def _default_user_pixmap() -> QPixmap | None:
    global _CACHED_DEFAULT_USER_PIXMAP
    if _CACHED_DEFAULT_USER_PIXMAP is False:
        _CACHED_DEFAULT_USER_PIXMAP = _load_pixmap(DEFAULT_USER_AVATAR_PATH)
    return _CACHED_DEFAULT_USER_PIXMAP or None


class ChatAvatar(QFrame):
    """Circular avatar for Adèle or the signed-in user."""

    def __init__(self, *, size: int = 52) -> None:
        super().__init__()
        self._display_size = size
        self._pixmap: QPixmap | None = None
        self._initial = "A"
        self._role = "assistant"
        self.setObjectName("chatAvatar")
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def set_assistant(self) -> None:
        """Use Adèle's official profile picture."""
        self._role = "assistant"
        self._pixmap = portrait_pixmap_for_display(self._display_size)
        self._initial = "A"
        self.update()

    def set_user(self, pixmap: QPixmap | None, initial: str) -> None:
        """Render the user's profile photo or premium fallback."""
        self._role = "user"
        if pixmap is not None and not pixmap.isNull():
            self._pixmap = pixmap
        else:
            self._pixmap = _default_user_pixmap()
        self._initial = (initial[:1].upper() if initial else "Y") or "Y"
        self.update()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        circle = QRectF(0.0, 0.0, float(self.width()), float(self.height()))

        clip_path = QPainterPath()
        clip_path.addEllipse(circle)

        if self._pixmap and not self._pixmap.isNull():
            painter.setClipPath(clip_path)
            if self._role == "assistant":
                x = circle.x() + (circle.width() - self._pixmap.width()) / 2
                y = circle.y() + (circle.height() - self._pixmap.height()) / 2
                painter.drawPixmap(int(x), int(y), self._pixmap)
            else:
                scaled = self._pixmap.scaled(
                    int(circle.width()),
                    int(circle.height()),
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                x = circle.x() + (circle.width() - scaled.width()) / 2
                y = circle.y() + (circle.height() - scaled.height()) / 2
                painter.drawPixmap(int(x), int(y), scaled)
            painter.setClipping(False)
            return

        painter.setClipping(False)
        gradient = QLinearGradient(circle.topLeft(), circle.bottomRight())
        if self._role == "assistant":
            gradient.setColorAt(0.0, QColor("#3a2f34"))
            gradient.setColorAt(1.0, QColor("#241f21"))
        else:
            gradient.setColorAt(0.0, QColor("#e9c9cf"))
            gradient.setColorAt(1.0, QColor("#c8a8ae"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(circle)

        font = painter.font()
        font.setFamily("Georgia")
        font.setPointSize(max(12, self.width() // 3))
        painter.setFont(font)
        text_color = QColor("#f8f8f8") if self._role == "assistant" else QColor("#2a2426")
        painter.setPen(text_color)
        painter.drawText(circle, Qt.AlignmentFlag.AlignCenter, self._initial)
