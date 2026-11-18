"""Minimal line icons shared across desktop modules."""

from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


def draw_line_icon(
    painter: QPainter,
    rect: QRectF,
    icon_name: str,
    color: str = "#a7b08a",
    stroke_scale: float = 1.0,
) -> None:
    """Paint a minimalist line icon inside the given rect."""
    size = min(rect.width(), rect.height())
    x_offset = rect.x() + (rect.width() - size) / 2
    y_offset = rect.y() + (rect.height() - size) / 2
    scale = size / 24

    def point(x: float, y: float) -> QPointF:
        return QPointF(x_offset + x * scale, y_offset + y * scale)

    painter.save()
    pen = QPen(QColor(color), max(1.4, 1.7 * scale * stroke_scale))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if icon_name == "sliders":
        painter.drawLine(point(4, 7), point(20, 7))
        painter.drawLine(point(4, 17), point(20, 17))
        painter.drawLine(point(8, 12), point(20, 12))
        painter.drawEllipse(
            QRectF(x_offset + 7 * scale, y_offset + 5.5 * scale, 3 * scale, 3 * scale)
        )
        painter.drawEllipse(
            QRectF(x_offset + 13 * scale, y_offset + 10.5 * scale, 3 * scale, 3 * scale)
        )
        painter.drawEllipse(
            QRectF(x_offset + 10 * scale, y_offset + 15.5 * scale, 3 * scale, 3 * scale)
        )
    elif icon_name == "shirt":
        path = QPainterPath()
        path.moveTo(point(8, 5))
        path.lineTo(point(5, 7))
        path.lineTo(point(3, 12))
        path.lineTo(point(6, 13))
        path.lineTo(point(7, 10))
        path.lineTo(point(7, 19))
        path.lineTo(point(17, 19))
        path.lineTo(point(17, 10))
        path.lineTo(point(18, 13))
        path.lineTo(point(21, 12))
        path.lineTo(point(19, 7))
        path.lineTo(point(16, 5))
        painter.drawPath(path)
    elif icon_name == "dress":
        path = QPainterPath()
        path.moveTo(point(9, 5))
        path.lineTo(point(15, 5))
        path.lineTo(point(14, 10))
        path.lineTo(point(19, 20))
        path.lineTo(point(5, 20))
        path.lineTo(point(10, 10))
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(point(10, 10), point(14, 10))
    elif icon_name == "coat":
        path = QPainterPath()
        path.moveTo(point(9, 5))
        path.lineTo(point(6, 8))
        path.lineTo(point(6, 20))
        path.lineTo(point(18, 20))
        path.lineTo(point(18, 8))
        path.lineTo(point(15, 5))
        painter.drawPath(path)
        painter.drawLine(point(12, 6), point(12, 20))
        painter.drawLine(point(9, 5), point(12, 9))
        painter.drawLine(point(15, 5), point(12, 9))
    elif icon_name == "shoe":
        path = QPainterPath()
        path.moveTo(point(4, 15))
        path.cubicTo(point(8, 15), point(10, 12), point(12, 9))
        path.lineTo(point(15, 13))
        path.cubicTo(point(18, 13), point(20, 14), point(21, 17))
        path.lineTo(point(5, 17))
        path.cubicTo(point(4, 17), point(4, 16), point(4, 15))
        painter.drawPath(path)
    elif icon_name == "bag":
        painter.drawRoundedRect(
            QRectF(x_offset + 5 * scale, y_offset + 9 * scale, 14 * scale, 11 * scale),
            2,
            2,
        )
        painter.drawArc(
            QRectF(x_offset + 8 * scale, y_offset + 5 * scale, 8 * scale, 8 * scale),
            0,
            180 * 16,
        )
    elif icon_name == "gem":
        path = QPainterPath()
        path.moveTo(point(12, 20))
        path.lineTo(point(4, 9))
        path.lineTo(point(8, 5))
        path.lineTo(point(16, 5))
        path.lineTo(point(20, 9))
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(point(4, 9), point(20, 9))
        painter.drawLine(point(8, 5), point(12, 20))
        painter.drawLine(point(16, 5), point(12, 20))
    elif icon_name == "image":
        painter.drawRoundedRect(
            QRectF(x_offset + 5 * scale, y_offset + 5 * scale, 14 * scale, 14 * scale),
            2,
            2,
        )
        painter.drawEllipse(
            QRectF(x_offset + 8 * scale, y_offset + 8 * scale, 2.4 * scale, 2.4 * scale)
        )
        painter.drawLine(point(7, 17), point(11, 13))
        painter.drawLine(point(11, 13), point(14, 16))
        painter.drawLine(point(14, 16), point(17, 12))
    elif icon_name == "send":
        painter.drawLine(point(5, 12), point(19, 12))
        painter.drawLine(point(14, 7), point(19, 12))
        painter.drawLine(point(14, 17), point(19, 12))
    elif icon_name == "edit":
        painter.drawLine(point(6, 17), point(17, 6))
        painter.drawLine(point(15, 5), point(19, 9))
        painter.drawLine(point(5, 19), point(9, 18))
    elif icon_name == "pencil":
        path = QPainterPath()
        path.moveTo(point(4, 20))
        path.lineTo(point(17, 7))
        path.lineTo(point(20, 10))
        path.lineTo(point(7, 23))
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(point(17, 7), point(20, 4))
        painter.drawLine(point(4, 20), point(7, 23))
    elif icon_name == "paperclip":
        path = QPainterPath()
        path.moveTo(point(14, 6))
        path.cubicTo(point(18, 6), point(19, 9), point(19, 12))
        path.lineTo(point(19, 16))
        path.cubicTo(point(19, 20), point(16, 21), point(13, 21))
        path.cubicTo(point(9, 21), point(8, 18), point(8, 15))
        path.lineTo(point(8, 10))
        path.cubicTo(point(8, 8), point(10, 7), point(12, 7))
        path.cubicTo(point(14, 7), point(15, 8), point(15, 10))
        path.lineTo(point(15, 15))
        path.cubicTo(point(15, 16), point(14, 17), point(13, 17))
        path.cubicTo(point(12, 17), point(11, 16), point(11, 15))
        path.lineTo(point(11, 9))
        painter.drawPath(path)
    elif icon_name == "x":
        painter.drawLine(point(7, 7), point(17, 17))
        painter.drawLine(point(17, 7), point(7, 17))
    elif icon_name == "briefcase":
        painter.drawRoundedRect(
            QRectF(x_offset + 4 * scale, y_offset + 9 * scale, 16 * scale, 11 * scale),
            2,
            2,
        )
        painter.drawLine(point(8, 9), point(8, 6))
        painter.drawLine(point(16, 9), point(16, 6))
        painter.drawLine(point(8, 6), point(16, 6))
    elif icon_name == "sun":
        painter.drawEllipse(
            QRectF(x_offset + 8 * scale, y_offset + 8 * scale, 8 * scale, 8 * scale)
        )
        painter.drawLine(point(12, 3), point(12, 5))
        painter.drawLine(point(12, 19), point(12, 21))
        painter.drawLine(point(3, 12), point(5, 12))
        painter.drawLine(point(19, 12), point(21, 12))
        painter.drawLine(point(5.5, 5.5), point(7, 7))
        painter.drawLine(point(17, 17), point(18.5, 18.5))
        painter.drawLine(point(18.5, 5.5), point(17, 7))
        painter.drawLine(point(7, 17), point(5.5, 18.5))
    elif icon_name == "menu":
        painter.drawEllipse(
            QRectF(x_offset + 10.5 * scale, y_offset + 5.5 * scale, 3 * scale, 3 * scale)
        )
        painter.drawEllipse(
            QRectF(x_offset + 10.5 * scale, y_offset + 10.5 * scale, 3 * scale, 3 * scale)
        )
        painter.drawEllipse(
            QRectF(x_offset + 10.5 * scale, y_offset + 15.5 * scale, 3 * scale, 3 * scale)
        )
    elif icon_name == "heart":
        path = QPainterPath()
        path.moveTo(point(12, 20))
        path.cubicTo(point(4, 14), point(2, 10), point(5, 7))
        path.cubicTo(point(8, 4), point(11, 6), point(12, 8))
        path.cubicTo(point(13, 6), point(16, 4), point(19, 7))
        path.cubicTo(point(22, 10), point(20, 14), point(12, 20))
        painter.drawPath(path)
    elif icon_name == "spark":
        painter.drawLine(point(12, 4), point(12, 9))
        painter.drawLine(point(12, 15), point(12, 20))
        painter.drawLine(point(4, 12), point(9, 12))
        painter.drawLine(point(15, 12), point(20, 12))
        painter.drawLine(point(6.5, 6.5), point(9.5, 9.5))
        painter.drawLine(point(14.5, 14.5), point(17.5, 17.5))
        painter.drawLine(point(17.5, 6.5), point(14.5, 9.5))
        painter.drawLine(point(9.5, 14.5), point(6.5, 17.5))
    elif icon_name == "palette":
        painter.drawEllipse(
            QRectF(x_offset + 4 * scale, y_offset + 4 * scale, 16 * scale, 16 * scale)
        )
        painter.drawEllipse(
            QRectF(x_offset + 8 * scale, y_offset + 7 * scale, 2.6 * scale, 2.6 * scale)
        )
        painter.drawEllipse(
            QRectF(x_offset + 13 * scale, y_offset + 7 * scale, 2.6 * scale, 2.6 * scale)
        )
        painter.drawEllipse(
            QRectF(x_offset + 8 * scale, y_offset + 12 * scale, 2.6 * scale, 2.6 * scale)
        )
        painter.drawEllipse(
            QRectF(x_offset + 13 * scale, y_offset + 12 * scale, 2.6 * scale, 2.6 * scale)
        )
    elif icon_name == "chart":
        painter.drawLine(point(5, 19), point(19, 19))
        painter.drawLine(point(7, 19), point(7, 12))
        painter.drawLine(point(12, 19), point(12, 8))
        painter.drawLine(point(17, 19), point(17, 14))
    elif icon_name == "layers":
        path = QPainterPath()
        path.moveTo(point(12, 4))
        path.lineTo(point(20, 9))
        path.lineTo(point(12, 14))
        path.lineTo(point(4, 9))
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(point(4, 13), point(12, 18))
        painter.drawLine(point(12, 18), point(20, 13))
    else:
        painter.drawLine(point(12, 3), point(12, 21))
        painter.drawLine(point(3, 12), point(21, 12))

    painter.restore()


class LineIcon(QWidget):
    """Small painted line icon using the Assorté palette."""

    def __init__(self, icon_name: str, *, size: int = 20, color: str = "#e9c9cf") -> None:
        super().__init__()
        self._icon_name = icon_name
        self._color = color
        self.setFixedSize(size, size)
        self.setObjectName("lineIcon")

    def set_color(self, color: str) -> None:
        """Update the icon stroke color and repaint."""
        if color != self._color:
            self._color = color
            self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        draw_line_icon(
            painter,
            QRectF(0, 0, self.width(), self.height()),
            self._icon_name,
            self._color,
        )
