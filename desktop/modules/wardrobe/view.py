"""Wardrobe desktop view."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QBoxLayout,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from shared.base import BaseView

WARDROBE_QSS_PATH = Path(__file__).with_name("wardrobe.qss")


def _responsive_grid_columns(
    available_width: int,
    *,
    min_card_width: int,
    gap: int,
    max_columns: int,
) -> int:
    width = max(min_card_width, available_width)
    return max(1, min(max_columns, (width + gap) // (min_card_width + gap)))


class _ElidedLabel(QLabel):
    """Single-line label that truncates with an ellipsis when space is tight."""

    def __init__(self, text: str = "", *, object_name: str = "") -> None:
        super().__init__()
        if object_name:
            self.setObjectName(object_name)
        self._full_text = text
        self.setWordWrap(False)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        self._refresh_text()

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        self._refresh_text()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._refresh_text()

    def _refresh_text(self) -> None:
        available_width = max(1, self.width())
        elided = self.fontMetrics().elidedText(
            self._full_text,
            Qt.TextElideMode.ElideRight,
            available_width,
        )
        self.setText(elided)
        self.setToolTip(self._full_text if elided != self._full_text else "")


FILTER_SEASON_OPTIONS = ["Spring", "Summer", "Fall", "Winter"]
ITEM_SEASON_OPTIONS = ["Spring", "Summer", "Fall", "Winter", "All season"]
OCCASION_OPTIONS = ["Everyday", "Work", "Evening", "Formal", "Travel", "Weekend"]
COLOR_FILTER_OPTIONS = [
    "Black",
    "White",
    "Beige",
    "Brown",
    "Navy",
    "Blue",
    "Light Blue",
    "Green",
    "Olive",
    "Sage Green",
    "Yellow",
    "Orange",
    "Red",
    "Burgundy",
    "Pink",
    "Purple",
    "Gray",
    "Silver",
    "Gold",
    "Multicolor",
]
COLOR_OPTIONS = COLOR_FILTER_OPTIONS
_COLOR_HEX: dict[str, str | tuple[str, ...]] = {
    "Black": "#111111",
    "White": "#f5f5f5",
    "Beige": "#d8c3a5",
    "Brown": "#7b5e42",
    "Navy": "#1f2a44",
    "Blue": "#4a78c2",
    "Light Blue": "#9ec5e8",
    "Green": "#5f8f6b",
    "Olive": "#6f7447",
    "Sage Green": "#9aa88d",
    "Yellow": "#d9c56d",
    "Orange": "#d8894f",
    "Red": "#b44a4a",
    "Burgundy": "#6f2f3f",
    "Pink": "#e9c9cf",
    "Purple": "#7a5f8f",
    "Gray": "#8a8a8a",
    "Silver": "#c0c0c0",
    "Gold": "#c9a24d",
    "Multicolor": ("#e9c9cf", "#4a78c2", "#d9c56d"),
    "Multi-color": ("#e9c9cf", "#4a78c2", "#d9c56d"),
}


def _color_swatch_icon(color_name: str, *, size: int = 14) -> QPixmap:
    """Render a circular swatch icon for a wardrobe color."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    rect = QRectF(1.0, 1.0, size - 2.0, size - 2.0)
    spec = _COLOR_HEX.get(color_name, "#a7b08a")
    if isinstance(spec, tuple):
        for index, hex_color in enumerate(spec):
            start_angle = index * (360 * 16 // len(spec))
            span_angle = 360 * 16 // len(spec)
            painter.setBrush(QColor(hex_color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPie(rect, start_angle, span_angle)
        painter.setPen(QPen(QColor("#2a2a2a"), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(rect)
    else:
        painter.setPen(QPen(QColor("#2a2a2a"), 1.0))
        painter.setBrush(QColor(spec))
        painter.drawEllipse(rect)
    painter.end()
    return pixmap


def _populate_color_filter(combo: QComboBox) -> None:
    """Fill a color filter combo with swatch icons."""
    from PySide6.QtGui import QIcon

    for color in COLOR_FILTER_OPTIONS:
        combo.addItem(QIcon(_color_swatch_icon(color)), color, color)


SEASON_OPTIONS = ITEM_SEASON_OPTIONS

CATEGORY_ICONS = {
    "tops": "shirt",
    "top": "shirt",
    "shirts": "shirt",
    "shirt": "shirt",
    "bottoms": "pants",
    "pants": "pants",
    "trousers": "pants",
    "dresses": "dress",
    "dress": "dress",
    "outerwear": "coat",
    "coats": "coat",
    "jackets": "coat",
    "shoes": "shoe",
    "shoe": "shoe",
    "bags": "bag",
    "bag": "bag",
    "jewelry": "gem",
    "jewellery": "gem",
    "accessories": "spark",
    "hats": "hat",
    "hat": "hat",
    "activewear": "shirt",
    "formal wear": "coat",
    "swimwear": "dress",
}


def _qss() -> str:
    return WARDROBE_QSS_PATH.read_text(encoding="utf-8")


def _category_icon_name(item: dict[str, Any]) -> str:
    raw_name = str(item.get("category_name") or item.get("category") or "").lower()
    return CATEGORY_ICONS.get(raw_name, "image")


def _draw_line_icon(
    painter: QPainter,
    rect: QRectF,
    icon_name: str,
    color: str = "#a7b08a",
    stroke_scale: float = 1.0,
) -> None:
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

    if icon_name == "search":
        painter.drawEllipse(
            QRectF(x_offset + 4 * scale, y_offset + 4 * scale, 10 * scale, 10 * scale)
        )
        painter.drawLine(point(12, 12), point(19, 19))
    elif icon_name == "sliders":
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
    elif icon_name == "plus":
        painter.drawLine(point(12, 5), point(12, 19))
        painter.drawLine(point(5, 12), point(19, 12))
    elif icon_name == "x":
        painter.drawLine(point(7, 7), point(17, 17))
        painter.drawLine(point(17, 7), point(7, 17))
    elif icon_name == "edit":
        painter.drawLine(point(6, 17), point(17, 6))
        painter.drawLine(point(15, 5), point(19, 9))
        painter.drawLine(point(5, 19), point(9, 18))
    elif icon_name == "trash":
        painter.drawLine(point(6, 8), point(18, 8))
        painter.drawRoundedRect(
            QRectF(x_offset + 7 * scale, y_offset + 9 * scale, 10 * scale, 10 * scale),
            1.5,
            1.5,
        )
        painter.drawLine(point(10, 5), point(14, 5))
        painter.drawLine(point(11, 11), point(11, 17))
        painter.drawLine(point(14, 11), point(14, 17))
    elif icon_name == "heart":
        path = QPainterPath()
        path.moveTo(point(12, 20))
        path.cubicTo(point(4, 14), point(2, 10), point(5, 7))
        path.cubicTo(point(8, 4), point(11, 6), point(12, 8))
        path.cubicTo(point(13, 6), point(16, 4), point(19, 7))
        path.cubicTo(point(22, 10), point(20, 14), point(12, 20))
        painter.drawPath(path)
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
    elif icon_name == "pants":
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
    elif icon_name == "hat":
        painter.drawArc(
            QRectF(x_offset + 7 * scale, y_offset + 6 * scale, 10 * scale, 10 * scale),
            0,
            180 * 16,
        )
        painter.drawLine(point(4, 15), point(20, 15))
        painter.drawLine(point(7, 15), point(9, 11))
        painter.drawLine(point(17, 15), point(15, 11))
    else:
        painter.drawLine(point(12, 3), point(12, 21))
        painter.drawLine(point(3, 12), point(21, 12))
        painter.drawLine(point(6, 6), point(18, 18))
        painter.drawLine(point(18, 6), point(6, 18))

    painter.restore()


class _LineIcon(QWidget):
    def __init__(self, icon_name: str, size: int = 20, color: str = "#a7b08a") -> None:
        super().__init__()
        self._icon_name = icon_name
        self._color = color
        self.setFixedSize(size, size)
        self.setObjectName("lineIcon")

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        _draw_line_icon(
            painter,
            QRectF(0, 0, self.width(), self.height()),
            self._icon_name,
            self._color,
        )


def _paint_contained_pixmap(
    painter: QPainter,
    width: int,
    height: int,
    pixmap: QPixmap,
    padding: int = 14,
) -> None:
    if pixmap.isNull():
        return
    inner_width = max(1, width - padding * 2)
    inner_height = max(1, height - padding * 2)
    scaled = pixmap.scaled(
        inner_width,
        inner_height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    x = padding + (inner_width - scaled.width()) // 2
    y = padding + (inner_height - scaled.height()) // 2
    painter.drawPixmap(x, y, scaled)


class _FavoriteControl(QPushButton):
    def __init__(self, label: str = "", *, interactive: bool = True) -> None:
        super().__init__()
        self._label = label
        self.setCheckable(True)
        self.setText(label)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("favoriteToggle" if label else "favoriteIconButton")
        if label:
            self.setMinimumHeight(42)
            self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        else:
            self.setFixedSize(50, 50)
            if not interactive:
                self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center_x = 22 if self._label else self.width() / 2
        center_y = self.height() / 2 + 1
        path = QPainterPath()
        path.moveTo(QPointF(center_x, center_y + 7.5))
        path.cubicTo(
            QPointF(center_x - 7, center_y + 2.3),
            QPointF(center_x - 8.5, center_y - 2),
            QPointF(center_x - 5.7, center_y - 4.6),
        )
        path.cubicTo(
            QPointF(center_x - 3.3, center_y - 6.8),
            QPointF(center_x - 0.8, center_y - 5.6),
            QPointF(center_x, center_y - 3.5),
        )
        path.cubicTo(
            QPointF(center_x + 0.8, center_y - 5.6),
            QPointF(center_x + 3.3, center_y - 6.8),
            QPointF(center_x + 5.7, center_y - 4.6),
        )
        path.cubicTo(
            QPointF(center_x + 8.5, center_y - 2),
            QPointF(center_x + 7, center_y + 2.3),
            QPointF(center_x, center_y + 7.5),
        )

        color = QColor("#a7b08a")
        pen = QPen(color, 1.7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(color if self.isChecked() else Qt.BrushStyle.NoBrush)
        painter.drawPath(path)


class _IconButton(QPushButton):
    def __init__(self, icon_name: str, accessible_name: str) -> None:
        super().__init__()
        self._icon_name = icon_name
        self.setObjectName("iconButton")
        self.setAccessibleName(accessible_name)
        self.setFixedSize(48, 48)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        icon_x = (self.width() - 20) / 2
        icon_y = (self.height() - 20) / 2
        _draw_line_icon(
            painter,
            QRectF(icon_x, icon_y, 20, 20),
            self._icon_name,
            "#a7b08a",
        )


class _ImageFrame(QFrame):
    def __init__(self, item: dict[str, Any], media_url_resolver, media_loader) -> None:
        super().__init__()
        self._item = item
        self._media_url_resolver = media_url_resolver
        self._media_loader = media_loader
        self._pixmap = self._load_pixmap(item.get("image_path"))
        self.setObjectName("itemImageFrame")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._update_image_height()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_image_height()

    def _update_image_height(self) -> None:
        width = max(1, self.width())
        target_height = max(168, min(248, int(width * 0.72)))
        self.setMinimumHeight(target_height)
        self.setMaximumHeight(target_height)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        if self._pixmap and not self._pixmap.isNull():
            _paint_contained_pixmap(painter, self.width(), self.height(), self._pixmap)
            return

        _draw_line_icon(
            painter,
            QRectF(self.width() / 2 - 20, self.height() / 2 - 20, 40, 40),
            _category_icon_name(self._item),
        )

    def _load_pixmap(self, path: str | None) -> QPixmap | None:
        media_url = self._media_url_resolver(path)
        if not media_url:
            return None
        try:
            content = self._media_loader(media_url)
        except Exception:
            return None
        pixmap = QPixmap()
        if not pixmap.loadFromData(content):
            return None
        return pixmap


class ImagePreview(QLabel):
    def __init__(self, fallback_text: str) -> None:
        super().__init__(fallback_text)
        self._preview_pixmap = QPixmap()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_preview_pixmap(self, pixmap: QPixmap) -> None:
        self._preview_pixmap = pixmap
        self.setText("")
        self.update()

    def paintEvent(self, event) -> None:
        if self._preview_pixmap.isNull():
            super().paintEvent(event)
            return

        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        scaled = self._preview_pixmap.scaled(
            max(1, self.width() - 28),
            max(1, self.height() - 28),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)


class WardrobeView(BaseView):
    """Complete desktop wardrobe screen."""

    route_name = "wardrobe"
    page_title = "Wardrobe"

    refresh_requested = Signal()
    search_changed = Signal(str)
    filters_changed = Signal()
    add_requested = Signal()
    edit_requested = Signal(object)
    delete_requested = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._categories: list[dict[str, Any]] = []
        self._items: list[dict[str, Any]] = []
        self._cards: list[ClothingCard] = []
        self._media_url_resolver = lambda path: None
        self._media_loader = lambda url: b""
        self._is_loading = False

        self.setObjectName("wardrobeView")
        self.setStyleSheet(_qss())

        self._search_input = QLineEdit()
        self._filter_button = _IconButton("sliders", "Toggle wardrobe filters")
        self._sort_combo = QComboBox()
        self._sort_combo.setMinimumWidth(140)
        self._sort_combo.setMaximumWidth(220)
        self._sort_combo.view().setMinimumWidth(200)
        self._sort_combo.view().setMaximumHeight(240)
        self._sort_combo.setMaxVisibleItems(8)
        self._sort_combo.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
        )
        self._add_button = QPushButton("+  Add Clothing")
        self._filters_panel = self._build_filters_panel()
        self._error_banner = QLabel()
        self._error_banner.setObjectName("errorBanner")
        self._loading_state = self._build_loading_state()
        self._stats_panel = self._build_stats_panel()
        self._categories_section = self._build_categories_section()
        self._recent_section = self._build_recent_section()
        self._discover_banner = self._build_discover_banner()
        self._grid_header = self._section_header("Clothing items", "Refresh")
        self._empty_state = self._build_empty_state()
        self._grid_host = QWidget()
        self._grid = QGridLayout(self._grid_host)
        self._grid.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
        )

        self._build()
        self._sync_filters_layout()
        self._connect_events()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_filters_layout()
        self._reflow_grid()
        if hasattr(self, "_title_label"):
            title_size = 42 if self.width() < 760 else 54 if self.width() < 1120 else 62
            self._title_label.setStyleSheet(
                f"font-size: {title_size}px; line-height: 0.95;"
            )

    def set_categories(self, categories: list[dict[str, Any]]) -> None:
        selected_category_id = str(self._category_filter.currentData() or "")
        self._categories = categories
        self._category_filter.blockSignals(True)
        self._category_filter.clear()
        self._category_filter.addItem("All categories", "")
        for category in categories:
            self._category_filter.addItem(str(category["name"]), str(category["id"]))
        if selected_category_id:
            selected_index = self._category_filter.findData(selected_category_id)
            if selected_index >= 0:
                self._category_filter.setCurrentIndex(selected_index)
        self._category_filter.blockSignals(False)

    def apply_category_filter(self, category_id: str) -> None:
        """Select a wardrobe category filter when navigating from the dashboard."""
        if not category_id:
            return

        for index in range(self._category_filter.count()):
            if str(self._category_filter.itemData(index) or "") == category_id:
                self._category_filter.blockSignals(True)
                self._category_filter.setCurrentIndex(index)
                self._category_filter.blockSignals(False)
                self._filters_panel.show()
                self.filters_changed.emit()
                return

    def current_filters(self) -> dict[str, Any]:
        return {
            "category_id": self._category_filter.currentData() or "",
            "season": self._season_filter.currentData() or "",
            "occasion": self._occasion_filter.currentData() or "",
            "color": self._color_filter.currentData() or "",
            "favorites_only": self._favorite_filter.isChecked(),
            "sort": self._sort_combo.currentData() or "newest",
        }

    def search_text(self) -> str:
        return self._search_input.text()

    def set_loading(self, is_loading: bool) -> None:
        self._is_loading = is_loading
        self._loading_state.setVisible(is_loading)
        self._add_button.setDisabled(is_loading)
        if is_loading:
            self._empty_state.hide()
            self._grid_host.hide()

    def show_error(self, message: str) -> None:
        self._error_banner.setText(message)
        self._error_banner.show()

    def clear_error(self) -> None:
        self._error_banner.clear()
        self._error_banner.hide()

    def render_items(
        self,
        items: list[dict[str, Any]],
        media_url_resolver,
        media_loader,
    ) -> None:
        self._items = items
        self._media_url_resolver = media_url_resolver
        self._media_loader = media_loader
        self._update_stats(items)
        self._render_category_cards(items)
        self._clear_cards()

        if not items:
            if self._has_active_filters():
                self._empty_title.setText("No pieces match your edit")
                self._empty_body.setText(
                    "Adjust the filters to reveal more of your wardrobe."
                )
            else:
                self._empty_title.setText("No clothing items yet")
                self._empty_body.setText(
                    "Begin with one refined piece and build the closet around it."
                )
            self._grid_host.hide()
            self._empty_state.show()
            return

        self._empty_state.hide()
        self._grid_host.show()
        self._cards = [
            ClothingCard(item, media_url_resolver, media_loader) for item in items
        ]
        for card in self._cards:
            card.edit_requested.connect(self.edit_requested.emit)
            card.delete_requested.connect(self.delete_requested.emit)
        self._reflow_grid()

    def open_item_dialog(
        self,
        categories: list[dict[str, Any]],
        item: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], Path | None] | None:
        dialog = ClothingItemDialog(categories, item, self._media_url_resolver, self)
        dialog.set_media_loader(self._media_loader)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.payload(), dialog.image_path()

    def open_metadata_review_dialog(
        self,
        item: dict[str, Any],
    ) -> tuple[str, dict[str, Any]] | None:
        """Show garment metadata review dialog.

        Returns ``(action, metadata)`` where action is ``save`` or ``reanalyze``,
        or ``None`` when dismissed.
        """
        dialog = GarmentMetadataReviewDialog(item, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        action = dialog.result_action()
        if action is None:
            return None
        return action, dialog.reviewed_metadata()

    def confirm_delete(self, item: dict[str, Any]) -> bool:
        dialog = DeleteClothingDialog(item, self)
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll_area = QScrollArea()
        scroll_area.setObjectName("wardrobeScroll")
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(scroll_area)

        page = QWidget()
        page.setObjectName("wardrobePage")
        scroll_area.setWidget(page)

        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        page_layout.addLayout(self._build_toolbar())
        page_layout.addWidget(self._filters_panel)
        page_layout.addWidget(self._error_banner)
        page_layout.addWidget(self._loading_state)

        self._grid_host.setObjectName("wardrobeGrid")
        self._grid_host.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(20)
        self._grid.setVerticalSpacing(20)
        page_layout.addWidget(self._grid_host)
        page_layout.addWidget(self._empty_state)

        self._filters_panel.hide()
        self._error_banner.hide()
        self._loading_state.hide()
        self._empty_state.hide()

    def _build_toolbar(self) -> QVBoxLayout:
        header = QVBoxLayout()
        header.setContentsMargins(0, 14, 0, 10)
        header.setSpacing(10)

        title_group = QWidget()
        title_group.setObjectName("titleGroup")
        title_group.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        title_layout = QVBoxLayout(title_group)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(6)

        kicker = QLabel("Wardrobe")
        kicker.setObjectName("wardrobeKicker")
        title = QLabel("Curated closet")
        title.setObjectName("wardrobeTitle")
        title.setWordWrap(True)
        title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._title_label = title
        title_layout.addWidget(kicker)
        title_layout.addWidget(title)
        header.addWidget(title_group)

        self._controls = QWidget()
        self._controls.setObjectName("wardrobeControls")
        self._controls.setFixedHeight(52)
        self._controls.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        controls_layout = QHBoxLayout(self._controls)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(12)

        search_box = QFrame()
        search_box.setObjectName("toolbarSearch")
        search_box.setFixedHeight(52)
        search_box.setMinimumWidth(180)
        search_box.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        search_layout = QHBoxLayout(search_box)
        search_layout.setContentsMargins(16, 0, 16, 0)
        search_layout.setSpacing(12)
        search_layout.addWidget(_LineIcon("search", 20, "#a7b08a"))
        self._search_input.setObjectName("wardrobeSearchInput")
        self._search_input.setPlaceholderText("Search pieces, brands...")
        self._search_input.setClearButtonEnabled(False)
        self._search_input.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self._search_input.setFixedHeight(48)
        self._search_input.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        search_layout.addWidget(self._search_input)

        self._sort_combo.setObjectName("toolbarSelect")
        self._sort_combo.addItem("Newest", "newest")
        self._sort_combo.addItem("Oldest", "oldest")
        self._sort_combo.addItem("Alphabetical", "alphabetical")

        self._add_button.setObjectName("primaryButton")
        self._add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_button.setFixedHeight(48)
        self._add_button.setMinimumWidth(170)
        self._add_button.setSizePolicy(
            QSizePolicy.Policy.Minimum,
            QSizePolicy.Policy.Fixed,
        )

        controls_layout.addWidget(search_box, stretch=1)
        controls_layout.addWidget(self._filter_button)
        controls_layout.addWidget(self._sort_combo)
        controls_layout.addWidget(self._add_button)

        header.addWidget(self._controls)
        return header

    def _build_filters_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("filtersPanel")
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._filters_layout = QGridLayout(panel)
        self._filters_layout.setContentsMargins(18, 18, 18, 18)
        self._filters_layout.setHorizontalSpacing(12)
        self._filters_layout.setVerticalSpacing(12)

        self._category_filter = self._filter_combo("All categories")
        self._season_filter = self._filter_combo("All seasons")
        for season in FILTER_SEASON_OPTIONS:
            self._season_filter.addItem(season, season)
        self._occasion_filter = self._filter_combo("All occasions")
        for occasion in OCCASION_OPTIONS:
            self._occasion_filter.addItem(occasion, occasion)
        self._color_filter = self._filter_combo("All colors")
        _populate_color_filter(self._color_filter)

        self._favorite_filter = _FavoriteControl("Favorites only")
        self._favorite_filter.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )
        clear_button = QPushButton("Clear filters")
        clear_button.setObjectName("clearButton")
        clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._category_field = self._filter_field("Category", self._category_filter)
        self._season_field = self._filter_field("Season", self._season_filter)
        self._occasion_field = self._filter_field("Occasion", self._occasion_filter)
        self._color_field = self._filter_field("Color", self._color_filter)
        self._favorite_field = self._filter_action(self._favorite_filter)
        self._clear_field = self._filter_action(clear_button)
        clear_button.clicked.connect(self._clear_filters)

        self._filters_layout.addWidget(self._category_field, 0, 0)
        self._filters_layout.addWidget(self._season_field, 0, 1)
        self._filters_layout.addWidget(self._occasion_field, 0, 2)
        self._filters_layout.addWidget(self._color_field, 0, 3)
        self._filters_layout.addWidget(self._favorite_field, 0, 4)
        self._filters_layout.addWidget(self._clear_field, 0, 5)
        for column in range(6):
            self._filters_layout.setColumnStretch(column, 1)
        return panel

    def _filter_combo(self, placeholder: str) -> QComboBox:
        combo = QComboBox()
        combo.setObjectName("filterSelect")
        combo.setMinimumWidth(150)
        combo.view().setMinimumWidth(220)
        combo.view().setMaximumHeight(240)
        combo.setMaxVisibleItems(8)
        combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        combo.addItem(placeholder, "")
        return combo

    def _filter_field(self, label: str, widget: QWidget) -> QWidget:
        field = QWidget()
        field.setObjectName("filterField")
        field.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(field)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        field_label = QLabel(label)
        field_label.setObjectName("filterLabel")
        layout.addWidget(field_label)
        layout.addWidget(widget)
        return field

    def _filter_action(self, widget: QWidget) -> QWidget:
        field = QWidget()
        field.setObjectName("filterActionField")
        field.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(field)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        spacer = QLabel("")
        spacer.setObjectName("filterLabelSpacer")
        layout.addWidget(spacer)
        layout.addWidget(widget)
        return field

    def _build_stats_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("wardrobeStats")
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(0, 2, 0, 14)
        layout.setSpacing(0)

        self._stat_labels: dict[str, QLabel] = {}
        for index, (key, label) in enumerate(
            [
                ("items", "Items"),
                ("outfits", "Outfits"),
                ("favorites", "Favorites"),
                ("categories", "Categories"),
            ]
        ):
            stat = QFrame()
            stat.setObjectName("statBlock")
            stat.setProperty("first", index == 0)
            stat_layout = QVBoxLayout(stat)
            stat_layout.setContentsMargins(16 if index else 0, 0, 16, 0)
            stat_layout.setSpacing(6)
            number = QLabel("0")
            number.setObjectName("statNumber")
            text = QLabel(label)
            text.setObjectName("statLabel")
            stat_layout.addWidget(number)
            stat_layout.addWidget(text)
            self._stat_labels[key] = number
            layout.addWidget(stat, stretch=1)

        add_button = QPushButton("+  Add Item")
        add_button.setObjectName("statsAddButton")
        add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        add_button.clicked.connect(self.add_requested.emit)
        layout.addWidget(add_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        return panel

    def _build_categories_section(self) -> QWidget:
        section = QWidget()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(self._section_header("Categories", "View all"))

        self._category_cards_host = QWidget()
        self._category_cards_host.setObjectName("categoryCards")
        self._category_cards = QHBoxLayout(self._category_cards_host)
        self._category_cards.setContentsMargins(0, 0, 0, 0)
        self._category_cards.setSpacing(14)
        layout.addWidget(self._category_cards_host)
        return section

    def _build_recent_section(self) -> QWidget:
        section = QWidget()
        section.setObjectName("section")
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self._section_header("Recent outfits", "View all"))
        empty = QLabel("No outfits yet.")
        empty.setObjectName("sectionEmptyText")
        layout.addWidget(empty)
        return section

    def _build_discover_banner(self) -> QFrame:
        banner = QFrame()
        banner.setObjectName("discoverBanner")
        layout = QHBoxLayout(banner)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(20)
        layout.addWidget(_LineIcon("spark", 24, "#a7b08a"))
        text = QLabel("Great style starts with knowing what's already in your closet.")
        text.setObjectName("discoverText")
        text.setWordWrap(True)
        layout.addWidget(text, stretch=1)
        action = QPushButton("Discover outfits  ›")
        action.setObjectName("discoverAction")
        layout.addWidget(action)
        return banner

    def _section_header(self, title: str, action: str) -> QWidget:
        header = QWidget()
        header.setObjectName("sectionHeader")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        title_label = QLabel(title)
        title_label.setObjectName("sectionTitle")
        action_button = QPushButton(action)
        action_button.setObjectName("sectionAction")
        if action.lower() == "refresh":
            action_button.clicked.connect(self.refresh_requested.emit)
        layout.addWidget(title_label)
        layout.addStretch(1)
        layout.addWidget(action_button)
        return header

    def _build_loading_state(self) -> QWidget:
        host = QWidget()
        host.setObjectName("skeletonGrid")
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        for index in range(6):
            card = QFrame()
            card.setObjectName("skeletonCard")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(0, 0, 0, 0)
            card_layout.setSpacing(0)
            image = QFrame()
            image.setObjectName("skeletonImage")
            image.setMinimumHeight(300)
            body = QFrame()
            body.setObjectName("skeletonBody")
            body_layout = QVBoxLayout(body)
            body_layout.setContentsMargins(18, 16, 18, 18)
            body_layout.setSpacing(12)
            for name in ["skeletonLineLarge", "skeletonLineSmall", "skeletonMeta"]:
                line = QFrame()
                line.setObjectName(name)
                body_layout.addWidget(line)
            card_layout.addWidget(image)
            card_layout.addWidget(body)
            grid.addWidget(card, index // 3, index % 3)
        return host

    def _build_empty_state(self) -> QWidget:
        empty = QFrame()
        empty.setObjectName("emptyState")
        layout = QVBoxLayout(empty)
        layout.setContentsMargins(24, 72, 24, 72)
        layout.setSpacing(18)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon = _LineIcon("shirt", 72)
        icon.setObjectName("emptyStateIcon")

        layout.addWidget(
            icon,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        self._empty_title = QLabel("Your closet is empty")
        self._empty_title.setObjectName("emptyTitle")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_body = QLabel(
            "Add your first piece to start building your curated wardrobe."
        )
        self._empty_body.setObjectName("emptyBody")
        self._empty_body.setWordWrap(True)
        self._empty_body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        button = QPushButton("+  Add your first clothing item")
        button.setObjectName("emptyButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(self.add_requested.emit)

        layout.addWidget(self._empty_title)
        layout.addWidget(self._empty_body)
        layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)
        return empty

    def _update_stats(self, items: list[dict[str, Any]]) -> None:
        self._stat_labels["items"].setText(str(len(items)))
        self._stat_labels["favorites"].setText(
            str(sum(1 for item in items if item.get("is_favorite")))
        )
        self._stat_labels["categories"].setText(str(len(self._categories)))

    def set_outfit_count(self, count: int) -> None:
        """Update the outfits stat from backend data."""
        self._stat_labels["outfits"].setText(str(count))

    def _render_category_cards(self, items: list[dict[str, Any]]) -> None:
        while self._category_cards.count():
            item = self._category_cards.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)

        counts: dict[str, int] = {}
        for item in items:
            category_id = str(item.get("category_id") or "")
            category_name = str(item.get("category_name") or "")
            for key in [category_id, category_name.lower()]:
                if key:
                    counts[key] = counts.get(key, 0) + 1

        categories = self._categories[:6]
        if not categories:
            categories = [
                {"id": "tops", "name": "Tops"},
                {"id": "bottoms", "name": "Bottoms"},
                {"id": "dresses", "name": "Dresses"},
                {"id": "outerwear", "name": "Outerwear"},
                {"id": "shoes", "name": "Shoes"},
                {"id": "accessories", "name": "Accessories"},
            ]

        for category in categories:
            category_id = str(category.get("id") or category.get("name") or "")
            category_name = str(category.get("name") or "Category")
            count = counts.get(category_id, counts.get(category_name.lower(), 0))
            card = CategoryCard(category_name, count)
            self._category_cards.addWidget(card, stretch=1)

    def _connect_events(self) -> None:
        self._search_input.textChanged.connect(self.search_changed.emit)
        self._filter_button.clicked.connect(
            lambda: self._filters_panel.setVisible(not self._filters_panel.isVisible())
        )
        self._sort_combo.currentIndexChanged.connect(
            lambda _index: self.filters_changed.emit()
        )
        self._category_filter.currentIndexChanged.connect(
            lambda _index: self.filters_changed.emit()
        )
        self._season_filter.currentIndexChanged.connect(
            lambda _index: self.filters_changed.emit()
        )
        self._occasion_filter.currentIndexChanged.connect(
            lambda _index: self.filters_changed.emit()
        )
        self._color_filter.currentIndexChanged.connect(
            lambda _index: self.filters_changed.emit()
        )
        self._favorite_filter.toggled.connect(
            lambda _checked: self.filters_changed.emit()
        )
        self._add_button.clicked.connect(self.add_requested.emit)

    def _clear_filters(self) -> None:
        self._search_input.clear()
        for combo in [
            self._category_filter,
            self._season_filter,
            self._occasion_filter,
            self._color_filter,
            self._sort_combo,
        ]:
            combo.blockSignals(True)
            combo.setCurrentIndex(0)
            combo.blockSignals(False)
        self._favorite_filter.blockSignals(True)
        self._favorite_filter.setChecked(False)
        self._favorite_filter.blockSignals(False)
        self.filters_changed.emit()

    def _clear_cards(self) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
        self._cards = []

    def _reflow_grid(self) -> None:
        if not self._cards:
            return
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                self._grid.removeWidget(widget)

        grid_gap = 20
        card_target_width = 268
        available_width = self._grid_host.width()
        if available_width <= 0:
            available_width = max(card_target_width, self.width() - 8)
        columns = _responsive_grid_columns(
            available_width,
            min_card_width=card_target_width,
            gap=grid_gap,
            max_columns=3,
        )
        for index, card in enumerate(self._cards):
            self._grid.addWidget(card, index // columns, index % columns)
        for column in range(columns):
            self._grid.setColumnStretch(column, 1)
        for column in range(columns, 10):
            self._grid.setColumnStretch(column, 0)

    def _sync_filters_layout(self) -> None:
        if not hasattr(self, "_filters_layout"):
            return
        if self.width() < 640:
            columns = 1
        elif self.width() < 980:
            columns = 2
        else:
            columns = 5

        field_widgets = [
            self._category_field,
            self._season_field,
            self._occasion_field,
            self._color_field,
            self._favorite_field,
            self._clear_field,
        ]

        while self._filters_layout.count():
            item = self._filters_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                self._filters_layout.removeWidget(widget)

        for index, widget in enumerate(field_widgets):
            self._filters_layout.addWidget(
                widget,
                index // columns,
                index % columns,
            )
        for column in range(columns):
            self._filters_layout.setColumnStretch(column, 1)

    def _has_active_filters(self) -> bool:
        return (
            bool(self._search_input.text().strip())
            or bool(self._category_filter.currentData())
            or bool(self._season_filter.currentData())
            or bool(self._occasion_filter.currentData())
            or bool(self._color_filter.currentData())
            or self._favorite_filter.isChecked()
        )


class _SvgIllustration(QLabel):
    def __init__(self, svg_data: bytes, width: int = 260, height: int = 168) -> None:
        super().__init__()
        self.setObjectName("emptyIllustration")
        self.setFixedSize(width, height)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap()
        if pixmap.loadFromData(svg_data, "SVG"):
            self.setPixmap(
                pixmap.scaled(
                    width,
                    height,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )


class CategoryCard(QFrame):
    def __init__(self, name: str, count: int) -> None:
        super().__init__()
        self._name = name
        self.setObjectName("categoryCard")
        self.setMinimumWidth(156)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        media = QFrame()
        media.setObjectName("categoryMedia")
        media_layout = QVBoxLayout(media)
        media_layout.setContentsMargins(0, 0, 0, 0)
        media_layout.addWidget(
            _LineIcon(CATEGORY_ICONS.get(name.lower(), "shirt"), 42, "#a7b08a"),
            alignment=Qt.AlignmentFlag.AlignCenter,
        )

        body = QFrame()
        body.setObjectName("categoryBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(16, 12, 16, 12)
        body_layout.setSpacing(6)
        title = QLabel(name)
        title.setObjectName("categoryName")
        meta = QLabel(f"{count} items")
        meta.setObjectName("categoryMeta")
        body_layout.addWidget(title)
        body_layout.addWidget(meta)

        layout.addWidget(media)
        layout.addWidget(body)


class ClothingCard(QFrame):
    """Wardrobe clothing card matching the React card structure."""

    edit_requested = Signal(object)
    delete_requested = Signal(object)

    def __init__(self, item: dict[str, Any], media_url_resolver, media_loader) -> None:
        super().__init__()
        self._item = item
        self.setObjectName("clothingCard")
        self.setMinimumWidth(268)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._build(media_url_resolver, media_loader)

    def _build(self, media_url_resolver, media_loader) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        image_wrap = QFrame()
        image_wrap.setObjectName("imageWrap")
        image_wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        image_layout = QGridLayout(image_wrap)
        image_layout.setContentsMargins(0, 0, 0, 0)
        image_layout.setSpacing(0)
        image_layout.addWidget(
            _ImageFrame(self._item, media_url_resolver, media_loader), 0, 0
        )
        image_layout.addWidget(
            self._card_favorite_control(),
            0,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )
        layout.addWidget(image_wrap)

        body = QFrame()
        body.setObjectName("itemBody")
        body.setAutoFillBackground(False)
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(18, 16, 18, 18)
        body_layout.setSpacing(14)

        heading = QHBoxLayout()
        heading.setSpacing(12)
        title_group = QWidget()
        title_group.setObjectName("cardTitleGroup")
        title_group.setAutoFillBackground(False)
        title_layout = QVBoxLayout(title_group)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(4)
        name = _ElidedLabel(str(self._item.get("name") or "Untitled"), object_name="itemName")
        brand = _ElidedLabel(str(self._item.get("brand") or "Unbranded"), object_name="itemBrand")
        title_layout.addWidget(name)
        title_layout.addWidget(brand)
        heading.addWidget(title_group, stretch=1)
        color = self._item.get("color")
        if color:
            chip = QLabel(str(color))
            chip.setObjectName("colorChip")
            chip.setWordWrap(False)
            heading.addWidget(chip, alignment=Qt.AlignmentFlag.AlignTop)
        body_layout.addLayout(heading)

        meta = QHBoxLayout()
        meta.setSpacing(10)
        for label, key, fallback in [
            ("Category", "category_name", "Uncategorized"),
            ("Season", "season", "Any"),
            ("Occasion", "occasion", "Open"),
        ]:
            meta.addWidget(
                self._meta_item(label, str(self._item.get(key) or fallback)),
                stretch=1,
            )
        body_layout.addLayout(meta)

        actions = QHBoxLayout()
        actions.setContentsMargins(0, 2, 0, 0)
        actions.setSpacing(10)
        edit_button = self._action_button("editButton", "Edit", "edit")
        delete_button = self._action_button("deleteButton", "Delete", "trash")
        edit_button.clicked.connect(
            lambda _checked=False: self.edit_requested.emit(self._item)
        )
        delete_button.clicked.connect(
            lambda _checked=False: self.delete_requested.emit(self._item)
        )
        actions.addWidget(edit_button, stretch=1)
        actions.addWidget(delete_button, stretch=1)
        body_layout.addLayout(actions)
        layout.addWidget(body)

    def _card_favorite_control(self) -> _FavoriteControl:
        favorite = _FavoriteControl(interactive=False)
        favorite.setChecked(bool(self._item.get("is_favorite")))
        return favorite

    def _meta_item(self, label: str, value: str) -> QWidget:
        item = QFrame()
        item.setObjectName("metaChip")
        item.setAutoFillBackground(False)
        item.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        item.setMinimumWidth(72)
        layout = QVBoxLayout(item)
        layout.setContentsMargins(10, 0, 8, 0)
        layout.setSpacing(4)
        label_widget = QLabel(label)
        label_widget.setObjectName("metaLabel")
        label_widget.setWordWrap(False)
        value_widget = _ElidedLabel(value, object_name="metaValue")
        layout.addWidget(label_widget)
        layout.addWidget(value_widget)
        return item

    def _action_button(
        self, object_name: str, text: str, icon_name: str
    ) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(object_name)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedHeight(40)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setProperty("iconName", icon_name)
        return button


class ClothingItemDialog(QDialog):
    """Add/edit clothing dialog."""

    def __init__(
        self,
        categories: list[dict[str, Any]],
        item: dict[str, Any] | None,
        media_url_resolver,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._categories = categories
        self._item = item
        self._image_path: Path | None = None
        self._media_url_resolver = media_url_resolver
        self._media_loader = lambda url: b""
        self.setWindowTitle("Edit clothing" if item else "Add clothing")
        self.setObjectName("clothingDialog")
        self.setMinimumWidth(520)
        self.resize(760, 820)
        self.setMaximumHeight(900)
        self.setStyleSheet(_qss())

        self._name_input = QLineEdit()
        self._brand_input = QLineEdit()
        self._color_input = QComboBox()
        self._notes_input = QTextEdit()
        self._category_combo = QComboBox()
        self._season_combo = QComboBox()
        self._occasion_combo = QComboBox()
        self._favorite_check = _FavoriteControl(interactive=True)
        self._favorite_check.setAccessibleName("Favorite")
        self._favorite_check.setToolTip("Favorite")
        self._preview = ImagePreview("Drag image here or browse")
        self._image_note = QLabel()
        self._name_error = QLabel("Name is required.")
        self._category_error = QLabel("Category is required.")
        self._color_error = QLabel("Color is required.")

        self._build()
        self._populate(item)

    def set_media_loader(self, media_loader) -> None:
        self._media_loader = media_loader
        self._show_existing_image()

    def payload(self) -> dict[str, Any]:
        return {
            "name": self._name_input.text().strip(),
            "category_id": self._category_combo.currentData(),
            "color": self._color_input.currentData(),
            "brand": self._optional(self._brand_input.text()),
            "size": None,
            "season": self._optional(self._season_combo.currentData()),
            "occasion": self._optional(self._occasion_combo.currentData()),
            "image_path": self._item.get("image_path") if self._item else None,
            "notes": self._optional(self._notes_input.toPlainText()),
            "is_favorite": self._favorite_check.isChecked(),
        }

    def image_path(self) -> Path | None:
        return self._image_path

    def accept(self) -> None:
        has_error = False
        if not self._name_input.text().strip():
            self._name_error.show()
            has_error = True
        else:
            self._name_error.hide()
        if not self._category_combo.currentData():
            self._category_error.show()
            has_error = True
        else:
            self._category_error.hide()
        if not self._color_input.currentData():
            self._color_error.show()
            has_error = True
        else:
            self._color_error.hide()
        if has_error:
            return
        super().accept()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("modalHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(28, 26, 28, 20)
        header_layout.setSpacing(18)
        title_group = QWidget()
        title_layout = QVBoxLayout(title_group)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(6)
        kicker = QLabel("Refine" if self._item else "New piece")
        kicker.setObjectName("modalKicker")
        title = QLabel("Edit clothing" if self._item else "Add clothing")
        title.setObjectName("modalTitle")
        title_layout.addWidget(kicker)
        title_layout.addWidget(title)
        header_layout.addWidget(title_group, stretch=1)
        layout.addWidget(header)

        scroll_area = QScrollArea()
        scroll_area.setObjectName("modalScroll")
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setSizeAdjustPolicy(QScrollArea.SizeAdjustPolicy.AdjustIgnored)

        form_widget = QWidget()
        form_widget.setObjectName("modalForm")
        form_widget.setMinimumWidth(0)
        form_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        form = QVBoxLayout(form_widget)
        form.setContentsMargins(24, 24, 24, 18)
        form.setSpacing(18)

        self._preview.setObjectName("uploadPreview")
        self._preview.setFixedHeight(230)
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        browse_button = QPushButton("Browse image")
        browse_button.setObjectName("secondaryButton")
        browse_button.clicked.connect(self._browse_image)
        self._image_note.setObjectName("imageNote")
        form.addWidget(self._preview)
        form.addWidget(self._image_note)
        form.addWidget(browse_button, alignment=Qt.AlignmentFlag.AlignLeft)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self._setup_form_controls()
        self._name_error.setObjectName("fieldError")
        self._category_error.setObjectName("fieldError")
        self._color_error.setObjectName("fieldError")
        self._name_error.hide()
        self._category_error.hide()
        self._color_error.hide()

        fields = [
            ("Name", self._name_input, self._name_error),
            ("Category", self._category_combo, self._category_error),
            ("Season", self._season_combo, None),
            ("Occasion", self._occasion_combo, None),
            ("Brand", self._brand_input, None),
            ("Color", self._color_input, self._color_error),
        ]
        for index, (label, widget, error_label) in enumerate(fields):
            column = index % 2
            row = (index // 2) * 3
            grid.addWidget(self._field_label(label), row, column)
            grid.addWidget(widget, row + 1, column)
            if error_label is not None:
                grid.addWidget(error_label, row + 2, column)
        form.addLayout(grid)

        form.addWidget(self._field_label("Notes"))
        self._notes_input.setObjectName("modalTextArea")
        self._notes_input.setFixedHeight(112)
        form.addWidget(self._notes_input)
        favorite_field = QWidget()
        favorite_field.setObjectName("modalField")
        favorite_layout = QVBoxLayout(favorite_field)
        favorite_layout.setContentsMargins(0, 0, 0, 0)
        favorite_layout.setSpacing(8)
        favorite_layout.addWidget(self._field_label("Favorite"))
        favorite_layout.addWidget(
            self._favorite_check,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        form.addWidget(favorite_field, alignment=Qt.AlignmentFlag.AlignLeft)

        scroll_area.setWidget(form_widget)
        layout.addWidget(scroll_area, stretch=1)

        action_bar = QWidget()
        action_bar.setObjectName("modalActions")
        action_bar_layout = QHBoxLayout(action_bar)
        action_bar_layout.setContentsMargins(24, 10, 24, 24)
        action_bar_layout.setSpacing(12)
        action_bar_layout.addStretch(1)
        actions = QHBoxLayout()
        actions.setSpacing(12)
        cancel_button = QPushButton("Cancel")
        cancel_button.setObjectName("secondaryButton")
        save_button = QPushButton("Save changes" if self._item else "Add clothing")
        save_button.setObjectName("primaryButton")
        cancel_button.clicked.connect(self.reject)
        save_button.clicked.connect(self.accept)
        actions.addWidget(cancel_button)
        actions.addWidget(save_button)
        action_bar_layout.addLayout(actions)
        layout.addWidget(action_bar)

    def _setup_form_controls(self) -> None:
        self._color_input.addItem("Select color", "")
        for color in COLOR_OPTIONS:
            self._color_input.addItem(color, color)
        self._category_combo.addItem("Select category", "")
        for category in self._categories:
            self._category_combo.addItem(str(category["name"]), str(category["id"]))
        self._season_combo.addItem("Any season", "")
        for season in SEASON_OPTIONS:
            self._season_combo.addItem(season, season)
        self._occasion_combo.addItem("Any occasion", "")
        for occasion in OCCASION_OPTIONS:
            self._occasion_combo.addItem(occasion, occasion)
        for widget in [
            self._name_input,
            self._brand_input,
            self._color_input,
            self._category_combo,
            self._season_combo,
            self._occasion_combo,
        ]:
            widget.setObjectName("modalInput")
            widget.setMinimumWidth(0)
            widget.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )
            if isinstance(widget, QComboBox):
                widget.view().setMinimumWidth(0)
                widget.view().setMaximumHeight(240)

    def _field_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("modalFieldLabel")
        return label

    def _populate(self, item: dict[str, Any] | None) -> None:
        if item is None:
            return
        self._name_input.setText(str(item.get("name") or ""))
        self._brand_input.setText(str(item.get("brand") or ""))
        self._set_combo_value(self._color_input, item.get("color"))
        self._notes_input.setPlainText(str(item.get("notes") or ""))
        self._favorite_check.setChecked(bool(item.get("is_favorite")))
        self._set_combo_value(self._category_combo, item.get("category_id"))
        self._set_combo_value(self._season_combo, item.get("season"))
        self._set_combo_value(self._occasion_combo, item.get("occasion"))
        self._show_existing_image()

    def _browse_image(self) -> None:
        filename, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Select clothing image",
            "",
            "Images (*.jpg *.jpeg *.png *.webp)",
        )
        if not filename:
            return
        self._image_path = Path(filename)
        pixmap = QPixmap(filename)
        if not pixmap.isNull():
            self._preview.set_preview_pixmap(pixmap)
        self._image_note.setText(f"{self._image_path.name} selected for preview")

    def _show_existing_image(self) -> None:
        if not self._item:
            return
        media_url = self._media_url_resolver(self._item.get("image_path"))
        if not media_url:
            return
        try:
            content = self._media_loader(media_url)
        except Exception:
            return
        pixmap = QPixmap()
        if pixmap.loadFromData(content):
            self._preview.set_preview_pixmap(pixmap)

    @staticmethod
    def _set_combo_value(combo: QComboBox, value: Any) -> None:
        if value is None:
            return
        index = combo.findData(str(value))
        if index >= 0:
            combo.setCurrentIndex(index)

    @staticmethod
    def _optional(value: Any) -> str | None:
        text = str(value or "").strip()
        return text or None


class DeleteClothingDialog(QDialog):
    def __init__(self, item: dict[str, Any], parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("deleteDialog")
        self.setWindowTitle("Delete clothing")
        self.setMinimumWidth(360)
        self.resize(440, 360)
        self.setStyleSheet(_qss())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        icon = _LineIcon("trash", 28, "#d4a35f")
        icon_wrap = QFrame()
        icon_wrap.setObjectName("deleteIconWrap")
        icon_layout = QVBoxLayout(icon_wrap)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.addWidget(icon, alignment=Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Delete this piece?")
        title.setObjectName("deleteTitle")
        item_name = item.get("name", "This item")
        body = QLabel(
            f"{item_name} will be permanently removed from your wardrobe. "
            "This action cannot be undone."
        )
        body.setObjectName("deleteBody")
        body.setWordWrap(True)
        body.setMinimumWidth(0)
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)

        actions = QHBoxLayout()
        actions.setSpacing(12)
        cancel_button = QPushButton("Cancel")
        cancel_button.setObjectName("secondaryButton")
        delete_button = QPushButton("Delete")
        delete_button.setObjectName("dangerButton")
        cancel_button.clicked.connect(self.reject)
        delete_button.clicked.connect(self.accept)
        actions.addWidget(cancel_button)
        actions.addWidget(delete_button)

        layout.addWidget(icon_wrap)
        layout.addWidget(title)
        layout.addWidget(body)
        layout.addLayout(actions)


class GarmentMetadataReviewDialog(QDialog):
    """Review automatically extracted fashion metadata after upload."""

    def __init__(self, item: dict[str, Any], parent: QWidget) -> None:
        super().__init__(parent)
        self._item = item
        self._action: str | None = None
        metadata = item.get("fashion_metadata") or {}
        self.setWindowTitle("Review garment details")
        self.setObjectName("garmentMetadataDialog")
        self.setMinimumWidth(460)

        self._category_input = QLineEdit(str(metadata.get("category") or item.get("category_name") or ""))
        self._color_input = QLineEdit(str(metadata.get("primary_color") or item.get("color") or ""))
        self._style_input = QLineEdit(self._top_style(metadata))
        self._season_input = QLineEdit(self._top_season(metadata, item))
        self._material_input = QLineEdit(str(metadata.get("material") or ""))
        self._pattern_input = QLineEdit(str(metadata.get("pattern") or ""))
        for field in (
            self._category_input,
            self._color_input,
            self._style_input,
            self._season_input,
            self._material_input,
            self._pattern_input,
        ):
            field.setReadOnly(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        title = QLabel(f"Review: {item.get('name', 'Garment')}")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)
        layout.addWidget(self._field_row("Category", self._category_input))
        layout.addWidget(self._field_row("Primary Color", self._color_input))
        layout.addWidget(self._field_row("Style", self._style_input))
        layout.addWidget(self._field_row("Season", self._season_input))
        layout.addWidget(self._field_row("Material", self._material_input))
        layout.addWidget(self._field_row("Pattern", self._pattern_input))

        actions = QHBoxLayout()
        actions.setSpacing(12)
        reanalyze_button = QPushButton("Reanalyze")
        reanalyze_button.setObjectName("secondaryButton")
        edit_button = QPushButton("Edit")
        edit_button.setObjectName("secondaryButton")
        save_button = QPushButton("Save")
        save_button.setObjectName("primaryButton")
        reanalyze_button.clicked.connect(self._accept_reanalyze)
        edit_button.clicked.connect(self._enable_edit)
        save_button.clicked.connect(self._accept_save)
        actions.addWidget(reanalyze_button)
        actions.addWidget(edit_button)
        actions.addWidget(save_button)
        layout.addLayout(actions)

    def result_action(self) -> str | None:
        return self._action

    def reviewed_metadata(self) -> dict[str, Any]:
        metadata = dict(self._item.get("fashion_metadata") or {})
        metadata.update(
            {
                "category": self._category_input.text().strip() or None,
                "primary_color": self._color_input.text().strip() or None,
                "material": self._material_input.text().strip() or None,
                "pattern": self._pattern_input.text().strip() or None,
                "suitable_seasons": [self._season_input.text().strip()]
                if self._season_input.text().strip()
                else metadata.get("suitable_seasons", []),
                "style_profiles": [{"value": self._style_input.text().strip(), "confidence": 0.9}]
                if self._style_input.text().strip()
                else metadata.get("style_profiles", []),
            }
        )
        return metadata

    def _accept_save(self) -> None:
        self._action = "save"
        self.accept()

    def _accept_reanalyze(self) -> None:
        self._action = "reanalyze"
        self.accept()

    def _enable_edit(self) -> None:
        for field in (
            self._category_input,
            self._color_input,
            self._style_input,
            self._season_input,
            self._material_input,
            self._pattern_input,
        ):
            field.setReadOnly(False)

    @staticmethod
    def _field_row(label: str, widget: QLineEdit) -> QWidget:
        row = QWidget()
        layout = QVBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        label_widget = QLabel(label)
        label_widget.setObjectName("metaLabel")
        layout.addWidget(label_widget)
        layout.addWidget(widget)
        return row

    @staticmethod
    def _top_style(metadata: dict[str, Any]) -> str:
        profiles = metadata.get("style_profiles") or []
        if profiles and isinstance(profiles[0], dict):
            return str(profiles[0].get("value") or "")
        return ""

    @staticmethod
    def _top_season(metadata: dict[str, Any], item: dict[str, Any]) -> str:
        seasons = metadata.get("suitable_seasons") or []
        if seasons:
            return str(seasons[0])
        return str(item.get("season") or "")

