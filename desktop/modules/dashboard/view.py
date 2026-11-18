"""Member dashboard UI for the desktop MVP module."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from shared.base import BaseView
from shared.widgets.adele_portrait_widget import AdelePortraitWidget

DASHBOARD_QSS_PATH = Path(__file__).with_name("dashboard.qss")
IMAGES_DIR = Path(__file__).resolve().parents[2] / "resources" / "images"
WOMEN_IMAGE_PATH = IMAGES_DIR / "women.png"
HERO_IMAGE_PATH = WOMEN_IMAGE_PATH
WORD_IMAGE_PATH = IMAGES_DIR / "word.png"
DRESS_IMAGE_PATH = IMAGES_DIR / "dress.png"
RIGHT_RAIL_MIN_WIDTH = 320
RIGHT_RAIL_MAX_WIDTH = 360
HERO_IMAGE_HEIGHT = 188
HERO_IMAGE_HEIGHT_NARROW = 164
HERO_IMAGE_MAX_WIDTH = 260
DASHBOARD_SURFACE_COLOR = QColor(15, 15, 16)
HERO_EDGE_FEATHER_X = 0.26
HERO_EDGE_FEATHER_TOP = 0.08
HERO_EDGE_FEATHER_BOTTOM = 0.34
CATEGORY_CARD_WIDTH = 138
CATEGORY_ROW_MIN_HEIGHT = 136
ADELE_PORTRAIT_SIZE = 80
DASHBOARD_TOP_PADDING = 0
MAIN_COLUMN_SECTION_GAP = 0
SECTION_LABEL_CONTENT_GAP = 6
RAIL_CARD_PADDING = 24
RAIL_CARD_INNER_GAP = 14
RAIL_CARD_STACK_GAP = 14


def _responsive_grid_columns(
    available_width: int,
    *,
    min_card_width: int,
    gap: int,
    max_columns: int,
) -> int:
    width = max(min_card_width, available_width)
    return max(1, min(max_columns, (width + gap) // (min_card_width + gap)))
SEASON_OPTIONS = ["Spring", "Summer", "Fall", "Winter"]
OCCASION_OPTIONS = [
    "Work",
    "Casual",
    "Evening",
    "Travel",
    "Formal",
    "Weekend",
    "Date Night",
]


class _ClickableFrame(QFrame):
    """Frame card that supports click navigation without button clipping."""

    clicked = Signal()

    def __init__(self, object_name: str) -> None:
        super().__init__()
        self.setObjectName(object_name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class _HoverCard(_ClickableFrame):
    """Card with subtle hover elevation."""

    def __init__(self, object_name: str) -> None:
        super().__init__(object_name)
        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setBlurRadius(18)
        self._shadow.setOffset(0, 2)
        self._shadow.setColor(QColor(0, 0, 0, 45))
        self.setGraphicsEffect(self._shadow)

    def enterEvent(self, event) -> None:
        self.setProperty("hovered", True)
        self._shadow.setBlurRadius(36)
        self._shadow.setOffset(0, 8)
        self._shadow.setColor(QColor(233, 201, 207, 55))
        self.style().unpolish(self)
        self.style().polish(self)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self.setProperty("hovered", False)
        self._shadow.setBlurRadius(18)
        self._shadow.setOffset(0, 2)
        self._shadow.setColor(QColor(0, 0, 0, 45))
        self.style().unpolish(self)
        self.style().polish(self)
        super().leaveEvent(event)


class _LineIcon(QWidget):
    """Small line icon drawn with the website accent palette."""

    def __init__(self, icon_name: str, size: int = 24, color: str = "#a7b08a") -> None:
        super().__init__()
        self._icon_name = icon_name
        self._color = QColor(color)
        self.setFixedSize(size, size)
        self.setObjectName("dashboardIcon")

    def paintEvent(self, event) -> None:
        super().paintEvent(event)

        w = self.width()
        scale = w / 24
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(self._color, max(1.4, 1.6 * scale))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        def point(x: float, y: float) -> QPointF:
            return QPointF(x * scale, y * scale)

        if self._icon_name == "search":
            painter.drawEllipse(QRectF(4 * scale, 4 * scale, 10 * scale, 10 * scale))
            painter.drawLine(point(12, 12), point(19, 19))
            return

        if self._icon_name == "bell":
            painter.drawArc(
                QRectF(6 * scale, 5 * scale, 12 * scale, 13 * scale),
                25 * 16,
                130 * 16,
            )
            painter.drawLine(point(6, 16), point(18, 16))
            painter.drawLine(point(10, 19), point(14, 19))
            return

        if self._icon_name == "menu":
            painter.drawLine(point(5, 7), point(19, 7))
            painter.drawLine(point(5, 12), point(19, 12))
            painter.drawLine(point(5, 17), point(19, 17))
            return

        if self._icon_name == "filter":
            painter.drawLine(point(4, 7), point(20, 7))
            painter.drawLine(point(7, 12), point(17, 12))
            painter.drawLine(point(10, 17), point(14, 17))
            return

        if self._icon_name == "plus":
            painter.drawLine(point(12, 5), point(12, 19))
            painter.drawLine(point(5, 12), point(19, 12))
            return

        if self._icon_name == "heart":
            path = QPainterPath()
            path.moveTo(point(12, 20))
            path.cubicTo(point(4, 14), point(2, 10), point(5, 7))
            path.cubicTo(point(8, 4), point(11, 6), point(12, 8))
            path.cubicTo(point(13, 6), point(16, 4), point(19, 7))
            path.cubicTo(point(22, 10), point(20, 14), point(12, 20))
            painter.drawPath(path)
            return

        if self._icon_name == "shirt":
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
            return

        if self._icon_name == "pants":
            path = QPainterPath()
            path.moveTo(point(8, 5))
            path.lineTo(point(16, 5))
            path.lineTo(point(17, 20))
            path.lineTo(point(13.5, 20))
            path.lineTo(point(12, 10))
            path.lineTo(point(10.5, 20))
            path.lineTo(point(7, 20))
            path.closeSubpath()
            painter.drawPath(path)
            painter.drawLine(point(12, 5), point(12, 10))
            return

        if self._icon_name == "dress":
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
            return

        if self._icon_name == "coat":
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
            return

        if self._icon_name == "shoe":
            path = QPainterPath()
            path.moveTo(point(4, 15))
            path.cubicTo(point(8, 15), point(10, 12), point(12, 9))
            path.lineTo(point(15, 13))
            path.cubicTo(point(18, 13), point(20, 14), point(21, 17))
            path.lineTo(point(5, 17))
            path.cubicTo(point(4, 17), point(4, 16), point(4, 15))
            painter.drawPath(path)
            return

        if self._icon_name == "bag":
            painter.drawRoundedRect(
                QRectF(5 * scale, 9 * scale, 14 * scale, 11 * scale),
                2,
                2,
            )
            painter.drawArc(
                QRectF(8 * scale, 5 * scale, 8 * scale, 8 * scale),
                0,
                180 * 16,
            )
            return

        if self._icon_name == "gem":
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
            return

        if self._icon_name == "hat":
            painter.drawArc(
                QRectF(7 * scale, 6 * scale, 10 * scale, 10 * scale),
                0,
                180 * 16,
            )
            painter.drawLine(point(4, 15), point(20, 15))
            painter.drawLine(point(7, 15), point(9, 11))
            painter.drawLine(point(17, 15), point(15, 11))
            return

        if self._icon_name == "belt":
            painter.drawRoundedRect(
                QRectF(4 * scale, 10 * scale, 16 * scale, 4 * scale),
                1,
                1,
            )
            painter.drawRoundedRect(
                QRectF(10 * scale, 8 * scale, 4 * scale, 8 * scale),
                1,
                1,
            )
            return

        if self._icon_name == "scarf":
            path = QPainterPath()
            path.moveTo(point(6, 8))
            path.cubicTo(point(10, 6), point(14, 10), point(18, 8))
            path.cubicTo(point(16, 12), point(12, 14), point(8, 18))
            path.cubicTo(point(7, 14), point(6, 11), point(6, 8))
            painter.drawPath(path)
            return

        if self._icon_name == "activewear":
            painter.drawLine(point(5, 12), point(19, 12))
            painter.drawEllipse(QRectF(3 * scale, 9 * scale, 6 * scale, 6 * scale))
            painter.drawEllipse(QRectF(15 * scale, 9 * scale, 6 * scale, 6 * scale))
            return

        if self._icon_name == "sleepwear":
            painter.drawArc(
                QRectF(7 * scale, 6 * scale, 10 * scale, 10 * scale),
                35 * 16,
                290 * 16,
            )
            return

        if self._icon_name == "swimwear":
            path = QPainterPath()
            path.moveTo(point(7, 8))
            path.lineTo(point(17, 8))
            path.lineTo(point(19, 18))
            path.lineTo(point(5, 18))
            path.closeSubpath()
            painter.drawPath(path)
            painter.drawLine(point(10, 8), point(12, 12))
            painter.drawLine(point(14, 8), point(12, 12))
            return

        if self._icon_name == "spark":
            painter.drawLine(point(12, 3), point(12, 21))
            painter.drawLine(point(3, 12), point(21, 12))
            painter.drawLine(point(6, 6), point(18, 18))
            painter.drawLine(point(18, 6), point(6, 18))
            return

        if self._icon_name == "calendar":
            painter.drawRoundedRect(
                QRectF(4 * scale, 5 * scale, 16 * scale, 15 * scale),
                2,
                2,
            )
            painter.drawLine(point(4, 9), point(20, 9))
            painter.drawLine(point(8, 3), point(8, 7))
            painter.drawLine(point(16, 3), point(16, 7))
            return

        if self._icon_name == "chevron":
            painter.drawLine(point(10, 7), point(15, 12))
            painter.drawLine(point(15, 12), point(10, 17))
            return

        if self._icon_name == "rotate":
            painter.drawArc(
                QRectF(5 * scale, 5 * scale, 14 * scale, 14 * scale),
                45 * 16,
                270 * 16,
            )
            painter.drawLine(point(6, 8), point(4, 5))
            painter.drawLine(point(6, 8), point(9, 7))
            return


class _CategoryScrollArea(QScrollArea):
    """Horizontal category strip with wheel-to-scroll support."""

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        if delta != 0:
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() - delta)
            event.accept()
            return
        super().wheelEvent(event)


class _HeroWordMark(QFrame):
    """Editorial wordmark displayed above the hero image."""

    def __init__(self, image_path: Path, *, max_width: int) -> None:
        super().__init__()
        self.setObjectName("heroWordMark")
        self._pixmap = QPixmap(str(image_path))
        self._max_width = max_width
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self._sync_size()

    def set_max_width(self, max_width: int) -> None:
        self._max_width = max_width
        self._sync_size()

    def _sync_size(self) -> None:
        if self._pixmap.isNull():
            self.setFixedSize(0, 0)
            return
        scaled_width = self._max_width
        scaled_height = max(
            1,
            int(self._pixmap.height() * scaled_width / max(1, self._pixmap.width())),
        )
        self.setFixedSize(scaled_width, scaled_height)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        scaled = self._pixmap.scaled(
            self.width(),
            self.height(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)


class _EditorialHeroImage(QWidget):
    """Editorial hero portrait vignetted into the dashboard surface."""

    def __init__(self, image_path: Path) -> None:
        super().__init__()
        self.setObjectName("heroImage")
        self._pixmap = QPixmap(str(image_path))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setSizePolicy(
            QSizePolicy.Policy.Maximum,
            QSizePolicy.Policy.Fixed,
        )

    @staticmethod
    def _surface_color(alpha: int) -> QColor:
        bg = DASHBOARD_SURFACE_COLOR
        return QColor(bg.red(), bg.green(), bg.blue(), max(0, min(255, alpha)))

    def _apply_dark_vignette(self, painter: QPainter, rect: QRectF) -> None:
        """Feather outer edges into the dashboard background without alpha halos."""
        cx = rect.center().x()
        cy = rect.center().y()

        left_end = rect.left() + rect.width() * HERO_EDGE_FEATHER_X
        left = QLinearGradient(rect.left(), cy, left_end, cy)
        left.setColorAt(0.0, self._surface_color(255))
        left.setColorAt(0.42, self._surface_color(170))
        left.setColorAt(0.76, self._surface_color(52))
        left.setColorAt(1.0, self._surface_color(0))
        painter.fillRect(rect, left)

        right_start = rect.right() - rect.width() * HERO_EDGE_FEATHER_X * 0.88
        right = QLinearGradient(right_start, cy, rect.right(), cy)
        right.setColorAt(0.0, self._surface_color(0))
        right.setColorAt(0.58, self._surface_color(44))
        right.setColorAt(1.0, self._surface_color(255))
        painter.fillRect(rect, right)

        top_end = rect.top() + rect.height() * HERO_EDGE_FEATHER_TOP
        top = QLinearGradient(cx, rect.top(), cx, top_end)
        top.setColorAt(0.0, self._surface_color(255))
        top.setColorAt(0.62, self._surface_color(72))
        top.setColorAt(1.0, self._surface_color(0))
        painter.fillRect(rect, top)

        bottom_start = rect.bottom() - rect.height() * HERO_EDGE_FEATHER_BOTTOM
        bottom = QLinearGradient(cx, bottom_start, cx, rect.bottom())
        bottom.setColorAt(0.0, self._surface_color(0))
        bottom.setColorAt(0.58, self._surface_color(84))
        bottom.setColorAt(1.0, self._surface_color(255))
        painter.fillRect(rect, bottom)

    def paintEvent(self, event) -> None:
        if self._pixmap.isNull():
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        rect = QRectF(self.rect())
        scaled = self._pixmap.scaled(
            max(1, self.width()),
            max(1, self.height()),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        y = min(0, (self.height() - scaled.height()) // 4)
        painter.drawPixmap(x, y, scaled)

        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        self._apply_dark_vignette(painter, rect)


class _HeroImage(QWidget):
    """Legacy hero image widget."""

    def __init__(self, image_path: Path) -> None:
        super().__init__()
        self.setObjectName("heroImage")
        self._pixmap = QPixmap(str(image_path))
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

    def paintEvent(self, event) -> None:
        if self._pixmap.isNull():
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        scaled = self._pixmap.scaled(
            self.width(),
            self.height(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        painter.drawPixmap(x, 0, scaled)


def _load_media_pixmap(
    image_path: str | None,
    media_url_resolver,
    media_loader,
) -> QPixmap | None:
    if media_url_resolver is None or media_loader is None:
        return None
    media_url = media_url_resolver(image_path)
    if not media_url:
        return None
    try:
        content = media_loader(media_url)
    except Exception:
        return None
    pixmap = QPixmap()
    if not pixmap.loadFromData(content):
        return None
    return pixmap


class _ItemThumb(QFrame):
    """Clothing thumbnail for dashboard wardrobe previews."""

    def __init__(
        self,
        item: dict[str, Any],
        media_url_resolver,
        media_loader,
    ) -> None:
        super().__init__()
        self._pixmap = _load_media_pixmap(
            item.get("image_path"),
            media_url_resolver,
            media_loader,
        )
        self.setObjectName("itemThumb")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumHeight(140)
        self.setMaximumHeight(140)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._fallback_icon = _LineIcon("spark", 36, "#a7b08a")
        layout.addWidget(
            self._fallback_icon,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        if self._pixmap and not self._pixmap.isNull():
            self._fallback_icon.hide()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._pixmap or self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        padding = 8
        inner_width = max(1, self.width() - padding * 2)
        inner_height = max(1, self.height() - padding * 2)
        scaled = self._pixmap.scaled(
            inner_width,
            inner_height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = padding + (inner_width - scaled.width()) // 2
        y = padding + (inner_height - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)


class _OutfitMedia(_ClickableFrame):
    """Outfit cover image for dashboard cards."""

    def __init__(
        self,
        outfit: dict[str, Any],
        media_url_resolver,
        media_loader,
    ) -> None:
        super().__init__("outfitMedia")
        image_path = outfit.get("image_path")
        if not image_path:
            for item in outfit.get("clothing_items") or []:
                if item.get("image_path"):
                    image_path = item["image_path"]
                    break
        self._pixmap = _load_media_pixmap(image_path, media_url_resolver, media_loader)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumHeight(140)
        self.setMaximumHeight(140)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._fallback_icon = _LineIcon("spark", 36, "#e9c9cf")
        layout.addWidget(
            self._fallback_icon,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        if self._pixmap and not self._pixmap.isNull():
            self._fallback_icon.hide()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._pixmap or self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        padding = 8
        inner_width = max(1, self.width() - padding * 2)
        inner_height = max(1, self.height() - padding * 2)
        scaled = self._pixmap.scaled(
            inner_width,
            inner_height,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = padding + (inner_width - scaled.width()) // 2
        y = padding + (inner_height - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)


class _CategoryIconBadge(QFrame):
    """Elegant line icon badge for wardrobe category cards."""

    def __init__(self, icon_name: str) -> None:
        super().__init__()
        self.setObjectName("categoryIconBadge")
        self.setFixedSize(58, 58)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(
            _LineIcon(icon_name, 28, "#e9c9cf"),
            alignment=Qt.AlignmentFlag.AlignCenter,
        )


class _CompactRecentCard(_HoverCard):
    """Small recently-added clothing card."""

    def __init__(self, item: dict[str, Any], media_url_resolver, media_loader) -> None:
        super().__init__("recentItemCard")
        self.setMinimumWidth(136)
        self.setMaximumWidth(172)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        media_wrap = QFrame()
        media_wrap.setObjectName("recentItemMediaWrap")
        media_layout = QGridLayout(media_wrap)
        media_layout.setContentsMargins(0, 0, 0, 0)
        media_layout.setSpacing(0)
        thumb = _ItemThumb(item, media_url_resolver, media_loader)
        thumb.setObjectName("recentItemThumb")
        thumb.setMinimumHeight(140)
        thumb.setMaximumHeight(140)
        media_layout.addWidget(thumb, 0, 0)
        if item.get("is_favorite"):
            heart = _LineIcon("heart", 16, "#e9c9cf")
            heart.setObjectName("recentItemHeart")
            media_layout.addWidget(
                heart,
                0,
                0,
                alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
            )
        layout.addWidget(media_wrap)

        name = QLabel(str(item.get("name") or "Untitled"))
        name.setObjectName("recentItemTitle")
        name.setWordWrap(True)
        layout.addWidget(name)


class DashboardView(BaseView):
    """React-inspired member dashboard screen."""

    route_name = "dashboard"
    page_title = "Dashboard"

    navigation_requested = Signal(str)
    wardrobe_category_requested = Signal(str)
    clothing_item_requested = Signal(str)
    outfit_inspiration_requested = Signal(str)
    calendar_requested = Signal()
    search_changed = Signal(str)
    filters_changed = Signal()
    clear_filters_requested = Signal()
    add_clothing_requested = Signal()
    create_outfit_requested = Signal()
    open_stylist_requested = Signal()

    def __init__(self, display_name: str = "there") -> None:
        super().__init__()
        self._display_name = display_name
        self.setObjectName("dashboardView")
        self._load_stylesheet()
        self._media_url_resolver = None
        self._media_loader = None
        self._category_cards: list[QWidget] = []
        self._category_row_host: QWidget | None = None
        self._category_scroll: QScrollArea | None = None
        self._hero_image: _EditorialHeroImage | None = None
        self._hero_word_mark: _HeroWordMark | None = None
        self._hero_visual: QFrame | None = None
        self._recent_item_cards: list[QWidget] = []
        self._recent_items_row = QHBoxLayout()
        self._outfit_cards: list[QWidget] = []
        self._loading_state: QWidget | None = None
        self._error_banner: QLabel | None = None
        self._empty_filter_message: QLabel | None = None
        self._filter_card: QFrame | None = None
        self._dashboard_scroll: QScrollArea | None = None
        self._inspiration_media: _OutfitMedia | None = None
        self._inspiration_title: QLabel | None = None
        self._inspiration_meta: QLabel | None = None
        self._inspiration_outfit_id: str | None = None
        self._hero_greeting_label: QLabel | None = None
        self._hero_headline_label: QLabel | None = None
        self._hero_subtitle_label: QLabel | None = None
        self._hero_stats_label: QLabel | None = None
        self._compact_stats_label: QLabel | None = None  # retained for presenter compatibility
        self._daily_inspiration_quote: QLabel | None = None
        self._calendar_body: QWidget | None = None
        self._calendar_body_layout: QVBoxLayout | None = None

        self._build_ui()
        self.set_recent_items([])
        self.set_recent_outfits([])
        self._connect_interactions()
        self._loading_state.hide()

    def search_text(self) -> str:
        return self._search_input.text()

    def current_filters(self) -> dict[str, Any]:
        return {
            "season": self._season_filter.currentData() or "",
            "occasion": self._occasion_filter.currentData() or "",
            "favorites_only": self._favorite_checkbox.isChecked(),
        }

    def reset_filters(self) -> None:
        self._season_filter.blockSignals(True)
        self._occasion_filter.blockSignals(True)
        self._favorite_checkbox.blockSignals(True)
        self._season_filter.setCurrentIndex(0)
        self._occasion_filter.setCurrentIndex(0)
        self._favorite_checkbox.setChecked(False)
        self._season_filter.blockSignals(False)
        self._occasion_filter.blockSignals(False)
        self._favorite_checkbox.blockSignals(False)

    def set_loading(self, is_loading: bool) -> None:
        if self._loading_state is not None:
            self._loading_state.setVisible(is_loading)
        self._content.setVisible(not is_loading)

    def show_error(self, message: str) -> None:
        if self._error_banner is not None:
            self._error_banner.setText(message)
            self._error_banner.show()
        self._content.hide()

    def clear_error(self) -> None:
        if self._error_banner is not None:
            self._error_banner.clear()
            self._error_banner.hide()
        self._content.show()

    def set_filter_state_active(self, is_active: bool) -> None:
        if hasattr(self, "_clear_filter_button"):
            self._clear_filter_button.setEnabled(is_active)

    def set_empty_filter_message_visible(self, is_visible: bool) -> None:
        if self._empty_filter_message is not None:
            self._empty_filter_message.setVisible(is_visible)

    def scroll_to_filters(self) -> None:
        if self._dashboard_scroll is not None and self._filter_card is not None:
            self._dashboard_scroll.ensureWidgetVisible(self._filter_card, 24, 24)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_responsive_layout()
        if self._category_cards:
            self._populate_category_row()

    @staticmethod
    def _empty_state(message: str) -> QWidget:
        panel = QFrame()
        panel.setObjectName("emptyState")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(24, 24, 24, 24)
        label = QLabel(message)
        label.setObjectName("emptyStateText")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        return panel

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("dashboardScroll")
        self._dashboard_scroll = scroll
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(scroll)

        self._loading_state = self._build_loading_state()
        root.addWidget(self._loading_state)

        self._error_banner = QLabel()
        self._error_banner.setObjectName("dashboardError")
        self._error_banner.hide()
        root.addWidget(self._error_banner)

        self._content = QWidget()
        self._content.setObjectName("dashboardContent")
        self._content.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        scroll.setWidget(self._content)

        content_layout = QHBoxLayout(self._content)
        content_layout.setContentsMargins(0, DASHBOARD_TOP_PADDING, 0, 0)
        content_layout.setSpacing(40)
        self._layout = content_layout

        self._main_column = self._build_main_column()
        self._main_column.setMinimumWidth(0)
        self._main_column.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        self._right_rail = self._build_right_rail()
        content_layout.addWidget(self._main_column, stretch=1)
        content_layout.addWidget(self._right_rail, stretch=0)
        self._sync_responsive_layout()

    def _build_main_column(self) -> QWidget:
        column = QWidget()
        column.setObjectName("mainColumn")
        column.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(MAIN_COLUMN_SECTION_GAP)

        layout.addWidget(self._build_editorial_hero())
        layout.addWidget(self._build_category_preview())
        layout.addWidget(self._build_recently_added())
        self._empty_filter_message = QLabel("No results match your search or filters.")
        self._empty_filter_message.setObjectName("emptyFilterMessage")
        self._empty_filter_message.hide()
        layout.addWidget(self._empty_filter_message)
        layout.addWidget(self._build_hidden_controls())
        return column

    def _build_editorial_hero(self) -> QWidget:
        hero = QFrame()
        hero.setObjectName("editorialHero")
        self._editorial_hero = hero
        hero.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        layout = QGridLayout(hero)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setHorizontalSpacing(48)
        layout.setColumnStretch(0, 7)
        layout.setColumnStretch(1, 4)

        copy = QWidget()
        copy.setObjectName("editorialHeroCopy")
        copy_layout = QVBoxLayout(copy)
        copy_layout.setContentsMargins(0, 30, 16, 0)
        copy_layout.setSpacing(0)

        greeting = QLabel(self.hero_greeting())
        greeting.setObjectName("heroGreeting")
        self._hero_greeting_label = greeting
        title = QLabel("Ready to style today?")
        title.setObjectName("heroEditorialTitle")
        title.setWordWrap(True)
        self._hero_headline_label = title
        self._hero_subtitle_label = None
        self._hero_stats_label = None

        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(10)
        self._hero_add_button = self._hero_button("Add Clothing", primary=True)
        self._hero_add_button.clicked.connect(self.add_clothing_requested.emit)
        self._hero_create_button = self._hero_button("Create Outfit", primary=False)
        self._hero_create_button.clicked.connect(self.create_outfit_requested.emit)
        actions.addWidget(self._hero_add_button)
        actions.addWidget(self._hero_create_button)
        actions.addStretch(1)

        copy_layout.addWidget(greeting)
        copy_layout.addSpacing(4)
        copy_layout.addWidget(title)
        copy_layout.addSpacing(8)
        copy_layout.addLayout(actions)
        layout.addWidget(copy, 0, 0, alignment=Qt.AlignmentFlag.AlignTop)

        visual = QWidget()
        visual.setObjectName("editorialHeroVisual")
        self._hero_visual = visual
        visual.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Preferred,
        )
        visual_layout = QVBoxLayout(visual)
        visual_layout.setContentsMargins(0, 0, 0, 0)
        visual_layout.setSpacing(6)
        hero_image_path = HERO_IMAGE_PATH if HERO_IMAGE_PATH.exists() else DRESS_IMAGE_PATH
        if WORD_IMAGE_PATH.exists():
            self._hero_word_mark = _HeroWordMark(
                WORD_IMAGE_PATH,
                max_width=HERO_IMAGE_MAX_WIDTH,
            )
            visual_layout.addWidget(
                self._hero_word_mark,
                alignment=Qt.AlignmentFlag.AlignHCenter,
            )
        self._hero_image = _EditorialHeroImage(hero_image_path)
        self._apply_hero_image_size(narrow=False)
        visual_layout.addWidget(
            self._hero_image,
            alignment=Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
        )
        layout.addWidget(
            visual,
            0,
            1,
            alignment=Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )
        return hero

    def _apply_hero_image_size(self, *, narrow: bool) -> None:
        if self._hero_image is None:
            return
        image_height = HERO_IMAGE_HEIGHT_NARROW if narrow else HERO_IMAGE_HEIGHT
        self._hero_image.setFixedHeight(image_height)
        self._hero_image.setFixedWidth(HERO_IMAGE_MAX_WIDTH)
        if hasattr(self, "_hero_visual") and self._hero_visual is not None:
            self._hero_visual.setMinimumWidth(HERO_IMAGE_MAX_WIDTH)
            self._hero_visual.setMaximumWidth(HERO_IMAGE_MAX_WIDTH)
        if self._hero_word_mark is not None:
            self._hero_word_mark.set_max_width(HERO_IMAGE_MAX_WIDTH)

    def _build_category_preview(self) -> QWidget:
        section = QWidget()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SECTION_LABEL_CONTENT_GAP)
        self._categories_view_all = self._link_button("View all")
        layout.addWidget(self._section_label("Your wardrobe", self._categories_view_all))

        self._category_row_host = QWidget()
        self._category_row_host.setObjectName("categoryRowHost")
        category_row = QHBoxLayout(self._category_row_host)
        category_row.setContentsMargins(0, 0, 0, 0)
        category_row.setSpacing(12)

        self._category_scroll = _CategoryScrollArea()
        self._category_scroll.setObjectName("categoryScroll")
        self._category_scroll.setWidget(self._category_row_host)
        self._category_scroll.setWidgetResizable(False)
        self._category_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._category_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._category_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._category_scroll.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
        )
        self._category_scroll.viewport().setContentsMargins(0, 0, 0, 0)
        self._category_scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        self._category_empty = self._empty_state("No categories available yet.")
        self._category_body = QVBoxLayout()
        self._category_body.setContentsMargins(0, 0, 0, 0)
        self._category_body.setSpacing(0)
        self._category_body.addWidget(self._category_scroll)
        self._category_body.addWidget(self._category_empty)
        self._category_empty.hide()
        self._category_scroll.setMinimumHeight(CATEGORY_ROW_MIN_HEIGHT)

        category_container = QWidget()
        category_container.setObjectName("categorySectionContent")
        category_container.setLayout(self._category_body)
        layout.addWidget(category_container)
        return section

    def _build_recently_added(self) -> QWidget:
        section = QWidget()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SECTION_LABEL_CONTENT_GAP)
        self._wardrobe_view_all = self._link_button("View all")
        layout.addWidget(self._section_label("Recently added", self._wardrobe_view_all))

        self._recent_items_row.setContentsMargins(0, 0, 0, 0)
        self._recent_items_row.setSpacing(12)

        self._recent_items_host = QWidget()
        self._recent_items_host.setObjectName("recentItemsHost")
        self._recent_items_host.setLayout(self._recent_items_row)
        self._recent_items_host.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        self._recent_empty = self._empty_state("Your latest additions will appear here.")

        self._recent_body = QVBoxLayout()
        self._recent_body.setContentsMargins(0, 0, 0, 0)
        self._recent_body.setSpacing(0)
        self._recent_body.addWidget(self._recent_items_host)
        self._recent_body.addWidget(self._recent_empty)

        recent_container = QWidget()
        recent_container.setObjectName("recentSectionContent")
        recent_container.setLayout(self._recent_body)
        layout.addWidget(recent_container)
        return section

    def _build_hidden_controls(self) -> QWidget:
        """Keep presenter-facing controls without showing management UI."""
        host = QWidget()
        host.hide()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._build_search_bar())
        layout.addWidget(self._build_filter_card())
        return host

    def _build_stylist_spotlight(self) -> QWidget:
        card = QFrame()
        card.setObjectName("stylistSpotlight")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(20)

        copy = QWidget()
        copy_layout = QVBoxLayout(copy)
        copy_layout.setContentsMargins(0, 0, 0, 0)
        copy_layout.setSpacing(8)
        kicker = QLabel("Your personal stylist")
        kicker.setObjectName("spotlightKicker")
        title = QLabel("Dress with confidence")
        title.setObjectName("spotlightTitle")
        title.setWordWrap(True)
        body = QLabel(
            "Ask for outfit ideas, occasion styling, and ways to wear what you already own."
        )
        body.setObjectName("spotlightBody")
        body.setWordWrap(True)
        copy_layout.addWidget(kicker)
        copy_layout.addWidget(title)
        copy_layout.addWidget(body)
        layout.addWidget(copy, stretch=1)

        self._stylist_open_button = self._action_button(
            "Open AI stylist",
            primary=True,
            icon_name="spark",
        )
        layout.addWidget(
            self._stylist_open_button,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        return card

    def _build_recent_wardrobe(self) -> QWidget:
        section = QWidget()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        self._wardrobe_view_all = self._link_button("View wardrobe")
        layout.addWidget(
            self._section_intro("From your closet", "Recently added", self._wardrobe_view_all)
        )

        self._wardrobe_grid.setContentsMargins(0, 0, 0, 0)
        self._wardrobe_grid.setHorizontalSpacing(14)
        self._wardrobe_grid.setVerticalSpacing(14)

        self._wardrobe_grid_host = QWidget()
        self._wardrobe_grid_host.setObjectName("wardrobeGridHost")
        self._wardrobe_grid_host.setLayout(self._wardrobe_grid)
        self._wardrobe_grid_host.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )

        self._wardrobe_empty = self._empty_state("Your closet is waiting for its first piece.")

        self._wardrobe_body = QVBoxLayout()
        self._wardrobe_body.setContentsMargins(0, 0, 0, 0)
        self._wardrobe_body.setSpacing(0)
        self._wardrobe_body.addWidget(self._wardrobe_grid_host)
        self._wardrobe_body.addWidget(self._wardrobe_empty)

        wardrobe_container = QWidget()
        wardrobe_container.setLayout(self._wardrobe_body)
        layout.addWidget(wardrobe_container)
        return section

    def _build_search_bar(self) -> QWidget:
        search = QFrame()
        search.setObjectName("searchBarCompact")
        layout = QHBoxLayout(search)
        layout.setContentsMargins(22, 0, 22, 0)
        layout.setSpacing(18)

        self._search_input = QLineEdit()
        self._search_input.setObjectName("searchInput")
        self._search_input.setPlaceholderText("Search your wardrobe...")

        self._search_filter_button = QPushButton()
        self._search_filter_button.setObjectName("filterButton")
        self._search_filter_button.setFixedSize(28, 28)
        self._search_filter_button.setCursor(Qt.CursorShape.PointingHandCursor)
        filter_layout = QHBoxLayout(self._search_filter_button)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.addWidget(
            _LineIcon("filter", 28, "#a7b08a"),
            alignment=Qt.AlignmentFlag.AlignCenter,
        )

        layout.addWidget(_LineIcon("search", 28, "#ffffff"))
        layout.addWidget(self._search_input, stretch=1)
        layout.addWidget(self._search_filter_button)
        return search

    def _build_stats_overview(self) -> QWidget:
        section = QWidget()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._add_item_button = self._action_button("Add item", primary=True, icon_name="plus")
        layout.addWidget(
            self._section_header("Wardrobe overview", self._add_item_button)
        )

        wrap = QWidget()
        wrap.setObjectName("statsWrap")
        self._stats_wrap_layout = QHBoxLayout(wrap)
        self._stats_wrap_layout.setContentsMargins(0, 24, 0, 24)
        self._stats_wrap_layout.setSpacing(0)

        stats = QWidget()
        stats.setObjectName("statsGrid")
        self._stats_layout = QHBoxLayout(stats)
        self._stats_layout.setContentsMargins(0, 0, 0, 0)
        self._stats_layout.setSpacing(0)
        self._stat_cards = []
        self._stat_value_labels = []
        for index, (label, route) in enumerate(
            [
                ("Items", "wardrobe"),
                ("Outfits", "outfits"),
                ("Favorites", "wardrobe"),
                ("Categories", "wardrobe"),
            ]
        ):
            card, value_label = self._stat_card("0", label, first=index == 0, route=route)
            self._stat_cards.append(card)
            self._stat_value_labels.append(value_label)

        self._stats_wrap_layout.addWidget(stats, stretch=1)

        layout.addWidget(wrap)
        return section

    def _build_category_strip(self) -> QWidget:
        section = QWidget()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        self._categories_view_all = self._link_button("View all")
        layout.addWidget(self._section_header("Categories", self._categories_view_all))

        self._category_grid.setContentsMargins(0, 0, 0, 0)
        self._category_grid.setHorizontalSpacing(12)
        self._category_grid.setVerticalSpacing(12)

        self._category_grid_host = QWidget()
        self._category_grid_host.setObjectName("categoryGridHost")
        self._category_grid_host.setLayout(self._category_grid)
        self._category_grid_host.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )

        self._category_empty = self._empty_state("No categories yet.")

        self._category_body = QVBoxLayout()
        self._category_body.setContentsMargins(0, 0, 0, 0)
        self._category_body.setSpacing(0)
        self._category_body.addWidget(self._category_grid_host)
        self._category_body.addWidget(self._category_empty)

        category_container = QWidget()
        category_container.setLayout(self._category_body)
        layout.addWidget(category_container)
        return section

    def _build_recent_outfits(self) -> QWidget:
        section = QWidget()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        self._outfits_view_all = self._link_button("View all looks")
        layout.addWidget(
            self._section_intro("Your looks", "Recently created", self._outfits_view_all)
        )

        self._outfits_grid = QGridLayout()
        self._outfits_grid.setContentsMargins(0, 0, 0, 0)
        self._outfits_grid.setHorizontalSpacing(14)
        self._outfits_grid.setVerticalSpacing(14)

        self._outfits_grid_host = QWidget()
        self._outfits_grid_host.setObjectName("outfitsGridHost")
        self._outfits_grid_host.setLayout(self._outfits_grid)
        self._outfits_grid_host.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )

        self._outfits_empty = self._empty_state("No outfits yet.")

        self._outfits_body = QVBoxLayout()
        self._outfits_body.setContentsMargins(0, 0, 0, 0)
        self._outfits_body.setSpacing(0)
        self._outfits_body.addWidget(self._outfits_grid_host)
        self._outfits_body.addWidget(self._outfits_empty)

        outfits_container = QWidget()
        outfits_container.setLayout(self._outfits_body)
        layout.addWidget(outfits_container)
        return section

    def _build_quote_banner(self) -> QWidget:
        banner = QFrame()
        banner.setObjectName("quoteBanner")
        banner.setMinimumHeight(88)
        banner.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        layout = QHBoxLayout(banner)
        layout.setContentsMargins(26, 20, 24, 20)
        layout.setSpacing(16)
        layout.addWidget(_LineIcon("spark", 27, "#a7b08a"))

        text = QLabel("Great style starts with knowing what's already in your closet.")
        text.setObjectName("quoteBannerText")
        text.setWordWrap(True)
        text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(text, stretch=1)

        action_group = QWidget()
        action_group.setObjectName("quoteBannerActions")
        self._quote_action_group = action_group
        action_group.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        action_layout = QHBoxLayout(action_group)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(8)
        self._quote_action = self._link_button("Discover outfits")
        self._quote_chevron = _LineIcon("chevron", 20, "#a7b08a")
        action_layout.addWidget(self._quote_action)
        action_layout.addWidget(
            self._quote_chevron,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        layout.addWidget(action_group, alignment=Qt.AlignmentFlag.AlignVCenter)
        return banner

    def _build_right_rail(self) -> QWidget:
        rail = QWidget()
        rail.setObjectName("rightRail")
        rail.setMinimumWidth(RIGHT_RAIL_MIN_WIDTH)
        rail.setMaximumWidth(RIGHT_RAIL_MAX_WIDTH)
        rail.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        layout = QVBoxLayout(rail)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(RAIL_CARD_STACK_GAP)
        layout.addWidget(self._build_ai_stylist_card())
        layout.addWidget(self._build_outfit_inspiration_card())
        layout.addWidget(self._build_upcoming_events_card())
        layout.addWidget(self._build_daily_inspiration_card())
        return rail

    def _build_ai_stylist_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("aiStylistCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
        )
        layout.setSpacing(RAIL_CARD_INNER_GAP)

        title = QLabel("Your AI Stylist")
        title.setObjectName("railSectionTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(title)

        portrait_wrap = QWidget()
        portrait_layout = QHBoxLayout(portrait_wrap)
        portrait_layout.setContentsMargins(0, 0, 0, 0)
        portrait_layout.addStretch(1)
        portrait_layout.addWidget(
            AdelePortraitWidget(size=ADELE_PORTRAIT_SIZE, object_name="stylistAvatar"),
        )
        portrait_layout.addStretch(1)
        layout.addWidget(portrait_wrap)

        intro_name = QLabel("Hi, I'm Adèle.")
        intro_name.setObjectName("stylistName")
        intro_name.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        intro_role = QLabel("Your personal stylist.")
        intro_role.setObjectName("stylistRole")
        intro_role.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        intro_role.setWordWrap(True)
        layout.addWidget(intro_name)
        layout.addWidget(intro_role)

        self._stylist_chat_button = self._action_button(
            "Chat with Adèle",
            primary=True,
            icon_name="chevron",
        )
        layout.addWidget(self._stylist_chat_button)
        return card

    def _build_outfit_inspiration_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("inspirationCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
        )
        layout.setSpacing(RAIL_CARD_INNER_GAP)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Outfit Inspiration")
        title.setObjectName("railSectionTitle")
        header.addWidget(title)
        header.addStretch(1)
        layout.addLayout(header)

        media_host = QFrame()
        media_host.setObjectName("inspirationMediaHost")
        media_layout = QVBoxLayout(media_host)
        media_layout.setContentsMargins(0, 0, 0, 0)
        self._inspiration_media = _OutfitMedia({}, None, None)
        self._inspiration_media.setMinimumHeight(220)
        self._inspiration_media.setMaximumHeight(220)
        media_layout.addWidget(self._inspiration_media)
        layout.addWidget(media_host)

        self._inspiration_title = QLabel("Curated for you")
        self._inspiration_title.setObjectName("inspirationTitle")
        self._inspiration_meta = QLabel("Elegant. Timeless. Effortless.")
        self._inspiration_meta.setObjectName("inspirationMeta")
        layout.addWidget(self._inspiration_title)
        layout.addWidget(self._inspiration_meta)
        return card

    def _build_upcoming_events_card(self) -> QWidget:
        return self._build_calendar_card()

    def _build_daily_inspiration_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("dailyInspirationCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
        )
        layout.setSpacing(RAIL_CARD_INNER_GAP)
        title = QLabel("Daily Inspiration")
        title.setObjectName("railSectionTitle")
        quote = QLabel("Great style starts with knowing what's already in your closet.")
        quote.setObjectName("dailyInspirationQuote")
        quote.setWordWrap(True)
        self._daily_inspiration_quote = quote
        layout.addWidget(title)
        layout.addWidget(quote)
        return card

    def _build_hero_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("heroCard")
        self._hero_card = card
        card.setMinimumHeight(HERO_BANNER_HEIGHT)
        layout = QGridLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(_HeroImage(DRESS_IMAGE_PATH), 0, 0)

        overlay = QWidget()
        overlay.setObjectName("heroOverlay")
        overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        overlay_layout = QVBoxLayout(overlay)
        overlay_layout.setContentsMargins(18, 0, 18, 14)
        overlay_layout.setSpacing(10)
        overlay_layout.addStretch(1)
        text = QLabel("<span>Simplicity</span><br>is the keynote of all true elegance.")
        text.setObjectName("heroQuoteText")
        text.setTextFormat(Qt.TextFormat.RichText)
        text.setWordWrap(True)
        line = QFrame()
        line.setObjectName("quoteLine")
        overlay_layout.addWidget(text)
        overlay_layout.addWidget(line, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(overlay, 0, 0)
        return card

    def _build_filter_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("filterCard")
        self._filter_card = card
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(14)
        title = QLabel("Filters")
        title.setObjectName("railTitle")
        header.addWidget(title)
        header.addStretch(1)
        self._clear_filter_button = self._small_button("Clear")
        self._clear_filter_button.setEnabled(False)
        header.addWidget(self._clear_filter_button)
        layout.addLayout(header)

        self._season_filter = self._select_combo(SEASON_OPTIONS, "All seasons")
        self._occasion_filter = self._select_combo(OCCASION_OPTIONS, "All occasions")
        for label, combo in (
            ("Season", self._season_filter),
            ("Occasion", self._occasion_filter),
        ):
            layout.addWidget(self._select_field(label, combo))

        self._favorite_checkbox = self._favorite_check()
        layout.addWidget(self._favorite_checkbox)
        return card

    def _build_calendar_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("calendarCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
            RAIL_CARD_PADDING,
        )
        layout.setSpacing(RAIL_CARD_INNER_GAP)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Upcoming Events")
        title.setObjectName("railSectionTitle")
        header.addWidget(title)
        header.addStretch(1)
        self._calendar_action = self._labeled_button(
            "View calendar",
            object_name="calendarAction",
            icon_name="calendar",
            icon_color="#e9c9cf",
            icon_size=15,
            margins=(0, 0, 0, 0),
            spacing=8,
        )
        header.addWidget(self._calendar_action)
        layout.addLayout(header)

        body = _ClickableFrame("calendarBody")
        self._calendar_body = body
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(16, 16, 16, 16)
        body_layout.setSpacing(12)
        self._calendar_body_layout = body_layout
        self._render_calendar_empty_state()
        layout.addWidget(body)
        return card

    def _render_calendar_empty_state(self) -> None:
        if self._calendar_body_layout is None:
            return
        while self._calendar_body_layout.count():
            item = self._calendar_body_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        icon_row = QHBoxLayout()
        icon_row.addStretch(1)
        icon_row.addWidget(_LineIcon("calendar", 28, "#e9c9cf"))
        icon_row.addStretch(1)
        message = QLabel("No upcoming events.\nAdd an event to get reminded before your plans.")
        message.setObjectName("calendarMessage")
        message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message.setWordWrap(True)
        self._calendar_body_layout.addLayout(icon_row)
        self._calendar_body_layout.addWidget(message)

    def _main_content_width(self) -> int:
        if hasattr(self, "_category_scroll") and self._category_scroll is not None:
            return self._category_scroll.width()
        if hasattr(self, "_category_row_host") and self._category_row_host is not None:
            return self._category_row_host.width()
        if hasattr(self, "_recent_items_host") and self._recent_items_host.width() > 0:
            return self._recent_items_host.width()
        if hasattr(self, "_main_column") and self._main_column.width() > 0:
            return self._main_column.width()

        width = self.width()
        if width >= 980:
            return max(320, width - RIGHT_RAIL_MAX_WIDTH - 34)
        return width

    def _sync_responsive_layout(self) -> None:
        if not hasattr(self, "_layout"):
            return

        width = self.width()
        narrow = width < 980
        direction = (
            QBoxLayout.Direction.TopToBottom
            if narrow
            else QBoxLayout.Direction.LeftToRight
        )
        self._layout.setDirection(direction)
        if narrow:
            self._right_rail.setMinimumWidth(0)
            self._right_rail.setMaximumWidth(16777215)
        else:
            self._right_rail.setMinimumWidth(RIGHT_RAIL_MIN_WIDTH)
            self._right_rail.setMaximumWidth(RIGHT_RAIL_MAX_WIDTH)

        if hasattr(self, "_editorial_hero"):
            self._apply_hero_image_size(narrow=narrow)

    def set_compact_stats(
        self,
        items: int,
        outfits: int,
        favorites: int,
        categories: int,
    ) -> None:
        """No-op: overview stats were removed from the home layout."""
        _ = (items, outfits, favorites, categories)

    def hero_greeting(self) -> str:
        return f"{self._greeting()}, {self._first_name()}."

    def set_hero_content(
        self,
        *,
        greeting: str,
        headline: str,
        subtitle: str,
        stats: tuple[str, ...],
    ) -> None:
        if self._hero_greeting_label is not None:
            self._hero_greeting_label.setText(greeting)
        if self._hero_headline_label is not None:
            self._hero_headline_label.setText(headline)
        if self._hero_subtitle_label is not None:
            self._hero_subtitle_label.setText(subtitle)
        if self._hero_stats_label is not None:
            if stats:
                self._hero_stats_label.setText(" · ".join(stats))
                self._hero_stats_label.show()
            else:
                self._hero_stats_label.clear()
                self._hero_stats_label.hide()

    def set_daily_inspiration(self, message: str) -> None:
        if self._daily_inspiration_quote is not None:
            self._daily_inspiration_quote.setText(message)

    def set_upcoming_events(self, events: list[dict[str, Any]]) -> None:
        if self._calendar_body_layout is None:
            return
        while self._calendar_body_layout.count():
            item = self._calendar_body_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        if not events:
            self._render_calendar_empty_state()
            return

        for event in events[:3]:
            row_host = _ClickableFrame("calendarEventRow")
            row_host.clicked.connect(self.calendar_requested.emit)
            row = QVBoxLayout(row_host)
            row.setSpacing(4)
            date_label = QLabel(str(event.get("date_label") or event.get("starts_at") or "Upcoming"))
            date_label.setObjectName("calendarEventDate")
            date_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            title_label = QLabel(str(event.get("title") or "Event"))
            title_label.setObjectName("calendarEventTitle")
            title_label.setWordWrap(True)
            title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            meta_parts = [
                str(value)
                for value in (
                    event.get("occasion"),
                    event.get("linked_outfit_name"),
                )
                if value
            ]
            meta_label = QLabel(" · ".join(meta_parts) if meta_parts else "Occasion pending")
            meta_label.setObjectName("calendarEventMeta")
            meta_label.setWordWrap(True)
            meta_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            row.addWidget(date_label)
            row.addWidget(title_label)
            row.addWidget(meta_label)
            self._calendar_body_layout.addWidget(row_host)

    def set_inspiration_outfit(
        self,
        outfit: dict[str, Any] | None,
        *,
        media_url_resolver=None,
        media_loader=None,
    ) -> None:
        """Update the outfit inspiration card in the right rail."""
        if self._inspiration_media is None or self._inspiration_title is None:
            return

        self._media_url_resolver = media_url_resolver
        self._media_loader = media_loader

        if not outfit:
            self._inspiration_outfit_id = None
            self._inspiration_title.setText("Curated for you")
            if self._inspiration_meta is not None:
                self._inspiration_meta.setText("Create a look to see inspiration here.")
            replacement = _OutfitMedia({}, media_url_resolver, media_loader)
            replacement.setMinimumHeight(220)
            replacement.setMaximumHeight(220)
            self._replace_inspiration_media(replacement)
            return

        self._inspiration_outfit_id = str(outfit.get("id") or "")
        self._inspiration_title.setText(str(outfit.get("name") or "Untitled look"))
        if self._inspiration_meta is not None:
            occasion = str(outfit.get("occasion") or "Everyday")
            style_bits = [
                str(outfit.get("style_label") or "").strip(),
                str(outfit.get("color_strategy") or "").strip(),
            ]
            detail = " · ".join(bit for bit in style_bits if bit)
            self._inspiration_meta.setText(
                f"{occasion} · {detail}" if detail else occasion
            )

        replacement = _OutfitMedia(outfit, media_url_resolver, media_loader)
        replacement.setMinimumHeight(220)
        replacement.setMaximumHeight(220)
        replacement.clicked.connect(self._emit_inspiration_outfit_requested)
        self._replace_inspiration_media(replacement)

    def set_categories(
        self,
        categories: list[dict[str, Any]],
    ) -> None:
        """Update wardrobe category preview cards."""
        self._category_cards = [
            self._category_card(
                category_id=str(entry.get("id") or ""),
                name=str(entry.get("name") or "Category"),
                count=int(entry.get("count") or 0),
                icon=entry.get("icon"),
            )
            for entry in categories
        ]
        self._populate_category_row()
        QTimer.singleShot(0, self._populate_category_row)

        has_categories = bool(self._category_cards)
        if self._category_scroll is not None:
            self._category_scroll.setVisible(True)
        if self._category_empty is not None:
            self._category_empty.setVisible(not has_categories)

    def _populate_category_row(self) -> None:
        if self._category_row_host is None:
            return

        row_layout = self._category_row_host.layout()
        if row_layout is None:
            return

        while row_layout.count():
            item = row_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

        for card in self._category_cards:
            card.show()
            row_layout.addWidget(card)

        spacing = row_layout.spacing()
        if self._category_cards:
            total_width = (
                CATEGORY_CARD_WIDTH * len(self._category_cards)
                + spacing * (len(self._category_cards) - 1)
            )
            self._category_row_host.setMinimumWidth(total_width)
            self._category_row_host.setFixedHeight(CATEGORY_ROW_MIN_HEIGHT)
        else:
            self._category_row_host.setMinimumWidth(0)
            self._category_row_host.setMinimumHeight(0)

        self._category_row_host.adjustSize()
        if self._category_scroll is not None:
            content_height = max(
                CATEGORY_ROW_MIN_HEIGHT,
                self._category_row_host.sizeHint().height(),
            )
            scroll_track = 8
            self._category_scroll.setMinimumHeight(content_height + scroll_track)
            self._category_scroll.setFixedHeight(content_height + scroll_track)
            self._category_scroll.setWidget(self._category_row_host)
            self._category_scroll.updateGeometry()

    def set_recent_items(
        self,
        items: list[dict[str, Any]],
        *,
        media_url_resolver=None,
        media_loader=None,
    ) -> None:
        """Update recently added clothing cards and category preview."""
        self._media_url_resolver = media_url_resolver
        self._media_loader = media_loader

        while self._recent_items_row.count():
            item = self._recent_items_row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

        self._recent_item_cards = []
        for entry in items[:5]:
            card = _CompactRecentCard(entry, media_url_resolver, media_loader)
            item_id = str(entry.get("id") or "")
            card.clicked.connect(
                lambda _checked=False, selected_id=item_id: self.clothing_item_requested.emit(
                    selected_id
                )
            )
            self._recent_item_cards.append(card)
            self._recent_items_row.addWidget(card)
        self._recent_items_row.addStretch(1)

        if self._recent_item_cards:
            self._recent_items_host.show()
            self._recent_empty.hide()
        else:
            self._recent_items_host.hide()
            self._recent_empty.show()

    def _emit_inspiration_outfit_requested(self) -> None:
        if self._inspiration_outfit_id:
            self.outfit_inspiration_requested.emit(self._inspiration_outfit_id)

    def set_recent_outfits(self, outfits: list[dict[str, Any]]) -> None:
        """Legacy hook retained for hidden outfit grids."""
        _ = outfits

    def _replace_inspiration_media(self, widget: _OutfitMedia) -> None:
        if self._inspiration_media is None:
            self._inspiration_media = widget
            return
        parent = self._inspiration_media.parentWidget()
        if parent is None:
            self._inspiration_media = widget
            return
        layout = parent.layout()
        if layout is None:
            self._inspiration_media = widget
            return
        layout.replaceWidget(self._inspiration_media, widget)
        self._inspiration_media.deleteLater()
        self._inspiration_media = widget

    def _relayout_wardrobe_grid(self, width: int) -> None:
        if not self._wardrobe_item_cards:
            return

        while self._wardrobe_grid.count():
            item = self._wardrobe_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

        columns = _responsive_grid_columns(
            width,
            min_card_width=168,
            gap=14,
            max_columns=3,
        )
        for index, card in enumerate(self._wardrobe_item_cards):
            self._wardrobe_grid.addWidget(card, index // columns, index % columns)
        for column in range(columns):
            self._wardrobe_grid.setColumnStretch(column, 1)
        for column in range(columns, 4):
            self._wardrobe_grid.setColumnStretch(column, 0)

    def _relayout_outfits_grid(self, width: int) -> None:
        if not self._outfit_cards:
            return

        while self._outfits_grid.count():
            item = self._outfits_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

        columns = _responsive_grid_columns(
            width,
            min_card_width=180,
            gap=12,
            max_columns=3,
        )
        for index, card in enumerate(self._outfit_cards):
            self._outfits_grid.addWidget(card, index // columns, index % columns)
        for column in range(columns):
            self._outfits_grid.setColumnStretch(column, 1)
        for column in range(columns, 4):
            self._outfits_grid.setColumnStretch(column, 0)

    def _relayout_stats(self, width: int) -> None:
        if not self._stat_cards:
            return

        while self._stats_layout.count():
            item = self._stats_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

        columns = 2 if width < 760 else 4
        if columns == 4:
            container = QWidget()
            container.setObjectName("statsRow")
            row_layout = QHBoxLayout(container)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(0)
            for index, card in enumerate(self._stat_cards):
                card.setProperty("first", index == 0)
                card.setProperty("stacked", False)
                card.style().unpolish(card)
                card.style().polish(card)
                row_layout.addWidget(card, stretch=1)
            self._stats_layout.addWidget(container)
            return

        grid_host = QWidget()
        grid_host.setObjectName("statsStack")
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(0)
        grid.setVerticalSpacing(22)
        for index, card in enumerate(self._stat_cards):
            card.setProperty("first", index % 2 == 0)
            card.setProperty("stacked", True)
            card.style().unpolish(card)
            card.style().polish(card)
            grid.addWidget(card, index // 2, index % 2)
        self._stats_layout.addWidget(grid_host)

    def _load_stylesheet(self) -> None:
        self.setStyleSheet(DASHBOARD_QSS_PATH.read_text(encoding="utf-8"))

    def _first_name(self) -> str:
        display_name = self._display_name.strip()
        if not display_name:
            return "there"
        if "@" in display_name:
            display_name = display_name.split("@", 1)[0]
        return display_name.split()[0]

    @staticmethod
    def _greeting() -> str:
        hour = datetime.now().hour
        if hour < 12:
            return "Good Morning"
        if hour < 17:
            return "Good Afternoon"
        return "Good Evening"

    @staticmethod
    def _section_label(
        text: str,
        action_button: QPushButton | None = None,
    ) -> QWidget:
        header = QWidget()
        header.setObjectName("sectionLabelRow")
        header.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        label = QLabel(text)
        label.setObjectName("sectionLabel")
        layout.addWidget(label)
        layout.addStretch(1)
        if action_button is not None:
            layout.addWidget(action_button)
        return header

    @staticmethod
    def _hero_button(label: str, *, primary: bool) -> QPushButton:
        button = QPushButton(label)
        button.setObjectName("heroPrimaryButton" if primary else "heroSecondaryButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        button.setMinimumHeight(36)
        button.setMinimumWidth(128)
        return button

    @staticmethod
    def _section_intro(
        kicker: str,
        title: str,
        action_button: QPushButton | None = None,
    ) -> QWidget:
        header = QWidget()
        header.setObjectName("sectionIntro")
        outer = QHBoxLayout(header)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(18)

        text_block = QWidget()
        layout = QVBoxLayout(text_block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        kicker_label = QLabel(kicker)
        kicker_label.setObjectName("sectionKicker")
        title_label = QLabel(title)
        title_label.setObjectName("sectionHeadline")
        layout.addWidget(kicker_label)
        layout.addWidget(title_label)
        outer.addWidget(text_block, stretch=1)
        if action_button is not None:
            outer.addWidget(
                action_button,
                alignment=Qt.AlignmentFlag.AlignTop,
            )
        return header

    @staticmethod
    def _section_header(title: str, action_button: QPushButton | None = None) -> QWidget:
        header = QWidget()
        header.setObjectName("sectionHeader")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        label = QLabel(title)
        label.setObjectName("sectionTitle")
        layout.addWidget(label)
        layout.addStretch(1)
        if action_button is not None:
            layout.addWidget(action_button)
        return header

    @staticmethod
    def _select_combo(options: list[str], placeholder: str) -> QComboBox:
        combo = QComboBox()
        combo.setObjectName("railSelect")
        combo.addItem(placeholder, "")
        for option in options:
            combo.addItem(option, option)
        return combo

    @staticmethod
    def _select_field(label: str, combo: QComboBox) -> QWidget:
        field = QWidget()
        field.setObjectName("railField")
        layout = QVBoxLayout(field)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        title = QLabel(label)
        title.setObjectName("railFieldLabel")
        layout.addWidget(title)
        layout.addWidget(combo)
        return field

    def _stat_card(self, value: str, label: str, *, first: bool, route: str) -> tuple[QWidget, QLabel]:
        button = QPushButton()
        button.setObjectName("stat")
        button.setProperty("first", first)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFlat(True)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        button.setMinimumHeight(78)
        layout = QVBoxLayout(button)
        layout.setContentsMargins(16 if first else 32, 10, 32, 10)
        layout.setSpacing(10)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetMinimumSize)
        number = QLabel(value)
        number.setObjectName("statNumber")
        number.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        text = QLabel(label)
        text.setObjectName("statLabel")
        text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(number)
        layout.addWidget(text)
        button.clicked.connect(lambda _checked=False, r=route: self.navigation_requested.emit(r))
        return button, number

    def _category_card(
        self,
        *,
        category_id: str,
        name: str,
        count: int,
        icon: str | None = None,
    ) -> QWidget:
        card = _HoverCard("categoryCard")
        card.setFixedWidth(CATEGORY_CARD_WIDTH)
        card.setMinimumHeight(CATEGORY_ROW_MIN_HEIGHT - 8)
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        if category_id:
            card.clicked.connect(
                lambda cid=category_id: self.wardrobe_category_requested.emit(cid)
            )
        else:
            card.clicked.connect(lambda: self.navigation_requested.emit("wardrobe"))
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(9)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(
            _CategoryIconBadge(self._category_icon(name, icon)),
            alignment=Qt.AlignmentFlag.AlignHCenter,
        )
        name_label = self._card_text(name, "categoryCardName")
        name_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        name_label.setWordWrap(True)
        layout.addWidget(name_label)
        count_text = f"{count} {'piece' if count == 1 else 'pieces'}"
        count_label = self._card_text(count_text, "categoryCardMeta")
        count_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(count_label)
        return card

    def _wardrobe_item_card(self, item: dict[str, Any]) -> QWidget:
        card = _ClickableFrame("wardrobeItemCard")
        card.setMinimumWidth(168)
        card.clicked.connect(lambda: self.navigation_requested.emit("wardrobe"))
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetMinimumSize)
        layout.addWidget(
            _ItemThumb(item, self._media_url_resolver, self._media_loader)
        )
        body = QWidget()
        body.setObjectName("cardBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(14, 12, 14, 14)
        body_layout.setSpacing(4)
        name_label = self._card_text(str(item.get("name") or "Untitled"), "cardName")
        name_label.setWordWrap(True)
        body_layout.addWidget(name_label)
        meta = str(item.get("category_name") or item.get("brand") or "In your closet")
        body_layout.addWidget(self._card_text(meta, "cardMeta"))
        layout.addWidget(body)
        return card

    def _outfit_card(self, outfit: dict[str, Any]) -> QWidget:
        name = str(outfit.get("name") or "Untitled")
        occasion = str(outfit.get("occasion") or "Any occasion")
        card = _ClickableFrame("outfitCard")
        card.setMinimumWidth(180)
        card.clicked.connect(lambda: self.navigation_requested.emit("outfits"))
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetMinimumSize)
        layout.addWidget(
            _OutfitMedia(outfit, self._media_url_resolver, self._media_loader)
        )
        body = QWidget()
        body.setObjectName("outfitBody")
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(14, 12, 14, 14)
        body_layout.setSpacing(10)
        text_stack = QWidget()
        text_layout = QVBoxLayout(text_stack)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(4)
        name_label = self._card_text(name, "cardName")
        name_label.setWordWrap(True)
        text_layout.addWidget(name_label)
        text_layout.addWidget(self._card_text(occasion, "cardMeta"))
        body_layout.addWidget(text_stack, stretch=1)
        if outfit.get("is_favorite"):
            body_layout.addWidget(_LineIcon("heart", 20))
        layout.addWidget(body)
        return card

    @staticmethod
    def _card_text(text: str, object_name: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName(object_name)
        return label

    @staticmethod
    def _category_icon(name: str, backend_icon: str | None = None) -> str:
        known_icons = {
            "shirt",
            "pants",
            "dress",
            "coat",
            "shoe",
            "bag",
            "gem",
            "hat",
            "belt",
            "scarf",
            "activewear",
            "sleepwear",
            "swimwear",
            "spark",
        }
        icon_aliases = {
            "jacket": "coat",
            "shoes": "shoe",
            "accessories": "spark",
            "activewear": "activewear",
            "pants": "pants",
            "tops": "shirt",
            "bottoms": "pants",
            "dresses": "dress",
            "outerwear": "coat",
            "bags": "bag",
            "jewelry": "gem",
            "jewellery": "gem",
            "hats": "hat",
            "scarves": "scarf",
            "belts": "belt",
            "sleepwear": "sleepwear",
            "swimwear": "swimwear",
            "lingerie": "sleepwear",
        }

        if backend_icon:
            normalized_icon = backend_icon.strip().lower()
            mapped = icon_aliases.get(normalized_icon, normalized_icon)
            if mapped in known_icons:
                return mapped

        normalized = name.strip().lower()
        slug_map = {
            "tops": "shirt",
            "bottoms": "pants",
            "dresses": "dress",
            "outerwear": "coat",
            "shoes": "shoe",
            "bags": "bag",
            "accessories": "spark",
            "jewelry": "gem",
            "activewear": "activewear",
            "sleepwear": "sleepwear",
            "swimwear": "swimwear",
            "hats": "hat",
            "scarves": "scarf",
            "belts": "belt",
        }
        if normalized in slug_map:
            return slug_map[normalized]
        if any(word in normalized for word in ("top", "shirt", "blouse", "tee")):
            return "shirt"
        if any(word in normalized for word in ("dress", "gown")):
            return "dress"
        if any(word in normalized for word in ("bag", "handbag", "purse")):
            return "bag"
        if any(word in normalized for word in ("shoe", "boot", "heel", "sneaker")):
            return "shoe"
        if any(word in normalized for word in ("jewel", "ring", "necklace", "earring")):
            return "gem"
        if any(word in normalized for word in ("scarf", "wrap")):
            return "scarf"
        if any(word in normalized for word in ("belt",)):
            return "belt"
        if "hat" in normalized or "cap" in normalized:
            return "hat"
        if any(word in normalized for word in ("sleep", "lounge", "pajama", "night")):
            return "sleepwear"
        if any(word in normalized for word in ("swim", "beach", "bikini")):
            return "swimwear"
        if any(word in normalized for word in ("active", "gym", "sport")):
            return "activewear"
        if any(word in normalized for word in ("accessor", "watch")):
            return "spark"
        if any(word in normalized for word in ("blazer", "coat", "jacket", "outer")):
            return "coat"
        if any(word in normalized for word in ("pant", "bottom", "skirt", "denim", "short")):
            return "pants"
        return "spark"

    @staticmethod
    def _labeled_button(
        label: str,
        *,
        object_name: str,
        icon_name: str | None = None,
        icon_color: str = "#ffffff",
        icon_size: int = 18,
        margins: tuple[int, int, int, int] = (20, 0, 20, 0),
        spacing: int = 10,
    ) -> QPushButton:
        button = QPushButton()
        button.setObjectName(object_name)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QHBoxLayout(button)
        layout.setContentsMargins(*margins)
        layout.setSpacing(spacing)
        if icon_name:
            layout.addWidget(_LineIcon(icon_name, icon_size, icon_color))
        text = QLabel(label)
        text.setObjectName(f"{object_name}Label")
        text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(text)
        return button

    @staticmethod
    def _action_button(
        label: str,
        *,
        primary: bool = False,
        icon_name: str | None = None,
    ) -> QPushButton:
        return DashboardView._labeled_button(
            label,
            object_name="primaryAction" if primary else "ghostAction",
            icon_name=icon_name,
            icon_color="#111111" if primary else "#ffffff",
        )

    @staticmethod
    def _small_button(label: str, *, icon_name: str | None = None) -> QPushButton:
        return DashboardView._labeled_button(
            label,
            object_name="smallAction",
            icon_name=icon_name,
            icon_color="#b9b9b9",
            icon_size=15,
            margins=(12, 0, 12, 0),
            spacing=8,
        )

    @staticmethod
    def _link_button(label: str, *, icon_name: str | None = None) -> QPushButton:
        return DashboardView._labeled_button(
            label,
            object_name="linkAction",
            icon_name=icon_name,
            icon_color="#e9c9cf",
            icon_size=15,
            margins=(0, 0, 0, 0),
            spacing=8,
        )

    @staticmethod
    def _favorite_check() -> QCheckBox:
        check = QCheckBox("Favorites only")
        check.setObjectName("favoriteCheckInput")
        return check

    def _build_loading_state(self) -> QWidget:
        host = QFrame()
        host.setObjectName("dashboardSkeleton")
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        for height in (120, 260, 220):
            block = QFrame()
            block.setObjectName("skeletonBlock")
            block.setFixedHeight(height)
            layout.addWidget(block)
        layout.addStretch(1)
        return host

    def _connect_interactions(self) -> None:
        self._search_input.textChanged.connect(self.search_changed.emit)
        self._search_filter_button.clicked.connect(self.scroll_to_filters)
        self._categories_view_all.clicked.connect(
            lambda: self.navigation_requested.emit("wardrobe")
        )
        self._wardrobe_view_all.clicked.connect(
            lambda: self.navigation_requested.emit("wardrobe")
        )
        self._stylist_chat_button.clicked.connect(self.open_stylist_requested.emit)
        self._calendar_action.clicked.connect(self.calendar_requested.emit)
        if self._calendar_body is not None:
            self._calendar_body.clicked.connect(self.calendar_requested.emit)
        self._clear_filter_button.clicked.connect(self.clear_filters_requested.emit)
        self._season_filter.currentIndexChanged.connect(lambda _index: self.filters_changed.emit())
        self._occasion_filter.currentIndexChanged.connect(lambda _index: self.filters_changed.emit())
        self._favorite_checkbox.toggled.connect(lambda _checked: self.filters_changed.emit())
