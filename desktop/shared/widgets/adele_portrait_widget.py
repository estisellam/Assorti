"""Circular Adèle portrait widget used across the desktop client."""

from __future__ import annotations

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame

from shared.adele_portrait import portrait_pixmap_for_display


class AdelePortraitWidget(QFrame):
    """Face-centered circular portrait with premium Quiet Luxury styling."""

    def __init__(self, *, size: int = 80, object_name: str = "adelePortrait") -> None:
        super().__init__()
        self._display_size = size
        self.setObjectName(object_name)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._pixmap: QPixmap | None = None
        self.reload_portrait()

    def display_size(self) -> int:
        return self._display_size

    def reload_portrait(self) -> None:
        """Reload portrait assets (picks up a replaced source image)."""
        self._pixmap = portrait_pixmap_for_display(self._display_size)
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        inset = 1.0
        circle = QRectF(
            inset,
            inset,
            self.width() - inset * 2,
            self.height() - inset * 2,
        )
        clip_path = QPainterPath()
        clip_path.addEllipse(circle)

        if self._pixmap is not None and not self._pixmap.isNull():
            painter.setClipPath(clip_path)
            x = circle.x() + (circle.width() - self._pixmap.width()) / 2
            y = circle.y() + (circle.height() - self._pixmap.height()) / 2
            painter.drawPixmap(int(x), int(y), self._pixmap)
            painter.setClipping(False)
        else:
            gradient = QLinearGradient(circle.topLeft(), circle.bottomRight())
            gradient.setColorAt(0.0, QColor("#3a2f34"))
            gradient.setColorAt(1.0, QColor("#241f21"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(gradient))
            painter.drawEllipse(circle)
            font = painter.font()
            font.setFamily("Georgia")
            font.setPointSize(max(12, self.width() // 4))
            painter.setFont(font)
            painter.setPen(QColor("#e9c9cf"))
            painter.drawText(circle, Qt.AlignmentFlag.AlignCenter, "A")

        painter.setPen(QPen(QColor(233, 201, 207, 90), 1.25))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(circle)


__all__ = ["AdelePortraitWidget"]
