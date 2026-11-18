"""Outfits desktop view."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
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

OUTFITS_QSS_PATH = Path(__file__).with_name("outfits.qss")

SEASON_OPTIONS = ["Spring", "Summer", "Fall", "Winter", "All season"]
FILTER_SEASON_OPTIONS = ["Spring", "Summer", "Fall", "Winter"]
OCCASION_OPTIONS = ["Everyday", "Work", "Evening", "Formal", "Travel", "Weekend"]
PREVIEW_SLOTS = ["Top", "Bottom", "Shoes", "Outerwear", "Accessories"]


def _qss() -> str:
    return OUTFITS_QSS_PATH.read_text(encoding="utf-8")


def _normalize_optional(value: str) -> str | None:
    trimmed = value.strip()
    return trimmed if trimmed else None


def _preview_slot(item: dict[str, Any]) -> str:
    label = f"{item.get('category_name', '')} {item.get('name', '')}".lower()
    if any(token in label for token in ("shoe", "boot", "sandal")):
        return "Shoes"
    if any(token in label for token in ("coat", "jacket", "blazer", "outer")):
        return "Outerwear"
    if any(token in label for token in ("bag", "belt", "jewel", "access")):
        return "Accessories"
    if any(token in label for token in ("pant", "jean", "skirt", "short", "bottom")):
        return "Bottom"
    return "Top"


def _responsive_grid_columns(
    available_width: int,
    *,
    min_card_width: int,
    gap: int,
    max_columns: int,
) -> int:
    width = max(min_card_width, available_width)
    return max(1, min(max_columns, (width + gap) // (min_card_width + gap)))


def _cover_path(outfit: dict[str, Any]) -> str | None:
    image_path = outfit.get("image_path")
    if image_path:
        return str(image_path)
    for item in outfit.get("clothing_items") or []:
        if item.get("image_path"):
            return str(item["image_path"])
    return None


def _enrich_outfit(
    outfit: dict[str, Any],
    clothing_items: list[dict[str, Any]],
) -> dict[str, Any]:
    lookup = {
        str(item["id"]): item
        for item in clothing_items
        if item.get("id") is not None
    }
    enriched = dict(outfit)
    merged_items: list[dict[str, Any]] = []
    for item in outfit.get("clothing_items") or []:
        merged = dict(item)
        item_id = str(item.get("id") or "")
        source = lookup.get(item_id)
        if source is None:
            merged_items.append(merged)
            continue
        for key in ("image_path", "name", "category_name", "brand", "color", "season", "occasion"):
            if not merged.get(key):
                merged[key] = source.get(key)
        merged_items.append(merged)
    enriched["clothing_items"] = merged_items
    if not enriched.get("image_path"):
        enriched["image_path"] = _cover_path(enriched)
    return enriched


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


def _load_clothing_pixmap(
    image_path: str | None,
    media_url_resolver,
    media_loader,
) -> QPixmap | None:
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


def _draw_line_icon(
    painter: QPainter,
    rect: QRectF,
    icon_name: str,
    color: str = "#a7b08a",
) -> None:
    size = min(rect.width(), rect.height())
    x_offset = rect.x() + (rect.width() - size) / 2
    y_offset = rect.y() + (rect.height() - size) / 2
    scale = size / 24

    def point(x: float, y: float) -> QPointF:
        return QPointF(x_offset + x * scale, y_offset + y * scale)

    painter.save()
    pen = QPen(QColor(color), max(1.4, 1.7 * scale))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if icon_name == "search":
        painter.drawEllipse(QRectF(x_offset + 4 * scale, y_offset + 4 * scale, 10 * scale, 10 * scale))
        painter.drawLine(point(12, 12), point(19, 19))
    elif icon_name == "sliders":
        painter.drawLine(point(4, 7), point(20, 7))
        painter.drawLine(point(4, 17), point(20, 17))
        painter.drawLine(point(8, 12), point(20, 12))
    elif icon_name == "plus":
        painter.drawLine(point(12, 5), point(12, 19))
        painter.drawLine(point(5, 12), point(19, 12))
    elif icon_name == "x":
        painter.drawLine(point(7, 7), point(17, 17))
        painter.drawLine(point(17, 7), point(7, 17))
    elif icon_name == "copy":
        painter.drawRoundedRect(QRectF(x_offset + 8 * scale, y_offset + 5 * scale, 11 * scale, 13 * scale), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(x_offset + 5 * scale, y_offset + 8 * scale, 11 * scale, 13 * scale), 1.5, 1.5)
    elif icon_name == "image":
        painter.drawRoundedRect(QRectF(x_offset + 5 * scale, y_offset + 5 * scale, 14 * scale, 14 * scale), 2, 2)
        painter.drawLine(point(7, 17), point(11, 13))
        painter.drawLine(point(11, 13), point(17, 12))
    elif icon_name == "heart":
        path = QPainterPath()
        path.moveTo(point(12, 20))
        path.cubicTo(point(4, 14), point(2, 10), point(5, 7))
        path.cubicTo(point(8, 4), point(11, 6), point(12, 8))
        path.cubicTo(point(13, 6), point(16, 4), point(19, 7))
        path.cubicTo(point(22, 10), point(20, 14), point(12, 20))
        painter.drawPath(path)
    elif icon_name == "spark":
        painter.drawLine(point(12.5, 3), point(12.5, 22))
        painter.drawLine(point(3, 12.5), point(22, 12.5))
    else:
        painter.drawLine(point(12, 3), point(12, 21))
        painter.drawLine(point(3, 12), point(21, 12))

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
        _draw_line_icon(painter, QRectF(0, 0, self.width(), self.height()), self._icon_name, self._color)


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
        _draw_line_icon(
            painter,
            QRectF((self.width() - 20) / 2, (self.height() - 20) / 2, 20, 20),
            self._icon_name,
        )


class _FavoriteControl(QPushButton):
    def __init__(self, label: str = "") -> None:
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


class _OutfitPreviewFrame(QFrame):
    """Multi-thumbnail outfit preview for outfit cards."""

    def __init__(
        self,
        outfit: dict[str, Any],
        media_url_resolver,
        media_loader,
    ) -> None:
        super().__init__()
        self.setObjectName("outfitPreviewFrame")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._update_preview_height()

        items = list(outfit.get("clothing_items") or [])
        layout = QGridLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        if not items:
            fallback = _ClothingImageFrame(
                _cover_path(outfit),
                media_url_resolver,
                media_loader,
                padding=8,
            )
            layout.addWidget(fallback, 0, 0, 2, 2)
            return

        overflow_count = max(0, len(items) - 4)

        if len(items) == 1:
            layout.addWidget(self._thumb(items[0], media_url_resolver, media_loader), 0, 0, 2, 2)
        elif len(items) == 2:
            layout.addWidget(self._thumb(items[0], media_url_resolver, media_loader), 0, 0, 2, 1)
            layout.addWidget(self._thumb(items[1], media_url_resolver, media_loader), 0, 1, 2, 1)
        elif len(items) == 3:
            layout.addWidget(self._thumb(items[0], media_url_resolver, media_loader), 0, 0)
            layout.addWidget(self._thumb(items[1], media_url_resolver, media_loader), 0, 1)
            layout.addWidget(self._thumb(items[2], media_url_resolver, media_loader), 1, 0, 1, 2)
        else:
            for index in range(4):
                cell = self._thumb(
                    items[index],
                    media_url_resolver,
                    media_loader,
                    overflow=f"+{overflow_count}" if index == 3 and overflow_count > 0 else None,
                )
                layout.addWidget(cell, index // 2, index % 2)

        for row in range(2):
            layout.setRowStretch(row, 1)
        for column in range(2):
            layout.setColumnStretch(column, 1)

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._update_preview_height()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._update_preview_height()

    def _update_preview_height(self) -> None:
        width = max(self.width(), self.parentWidget().width() if self.parentWidget() else 0)
        target_height = max(145, min(215, int(width * 12 / 16)))
        self.setMinimumHeight(target_height)
        self.setMaximumHeight(target_height)

    @staticmethod
    def _thumb(
        item: dict[str, Any],
        media_url_resolver,
        media_loader,
        overflow: str | None = None,
    ) -> QWidget:
        if overflow is None:
            frame = _ClothingImageFrame(
                item.get("image_path"),
                media_url_resolver,
                media_loader,
                padding=8,
            )
            frame.setObjectName("outfitPreviewThumb")
            return frame

        cell = QFrame()
        cell.setObjectName("outfitPreviewThumb")
        cell.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        stack = QGridLayout(cell)
        stack.setContentsMargins(0, 0, 0, 0)
        thumb = _ClothingImageFrame(
            item.get("image_path"),
            media_url_resolver,
            media_loader,
            padding=8,
        )
        badge = QLabel(overflow)
        badge.setObjectName("previewOverflow")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stack.addWidget(thumb, 0, 0)
        stack.addWidget(badge, 0, 0)
        return cell


class _ClothingImageFrame(QFrame):
    """Thumbnail frame that keeps clothing images fully visible."""

    def __init__(
        self,
        image_path: str | None,
        media_url_resolver,
        media_loader,
        padding: int = 10,
    ) -> None:
        super().__init__()
        self._padding = padding
        self._pixmap = _load_clothing_pixmap(image_path, media_url_resolver, media_loader)
        self.setObjectName("selectorImageFrame")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumSize(48, 48)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self._pixmap and not self._pixmap.isNull():
            _paint_contained_pixmap(
                painter,
                self.width(),
                self.height(),
                self._pixmap,
                self._padding,
            )
            return
        _draw_line_icon(
            painter,
            QRectF(self.width() / 2 - 14, self.height() / 2 - 14, 28, 28),
            "image",
        )


class _ClothingSelectorCard(QPushButton):
    """Selectable clothing card with thumbnail, name, and category."""

    def __init__(
        self,
        item: dict[str, Any],
        media_url_resolver,
        media_loader,
    ) -> None:
        super().__init__()
        self._item_id = str(item.get("id") or "")
        self.setObjectName("selectorItem")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(136)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 9, 9, 9)
        layout.setSpacing(8)

        image = _ClothingImageFrame(
            item.get("image_path"),
            media_url_resolver,
            media_loader,
        )
        image.setFixedHeight(120)
        image.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        name = QLabel(str(item.get("name") or "Untitled"))
        name.setObjectName("selectorItemName")
        name.setWordWrap(True)
        name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        meta = QLabel(str(item.get("category_name") or "Piece"))
        meta.setObjectName("selectorItemMeta")
        meta.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(image)
        layout.addWidget(name)
        layout.addWidget(meta)

    @property
    def item_id(self) -> str:
        return self._item_id


class OutfitCard(QFrame):
    """Outfit card matching the React card structure."""

    edit_requested = Signal(object)
    duplicate_requested = Signal(object)
    delete_requested = Signal(object)

    def __init__(self, outfit: dict[str, Any], media_url_resolver, media_loader) -> None:
        super().__init__()
        self._outfit = outfit
        self.setObjectName("outfitCard")
        self.setMinimumWidth(240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._build(media_url_resolver, media_loader)

    def _build(self, media_url_resolver, media_loader) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        cover_wrap = QFrame()
        cover_wrap.setObjectName("coverWrap")
        cover_wrap.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        cover_wrap.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        cover_layout = QGridLayout(cover_wrap)
        cover_layout.setContentsMargins(0, 0, 0, 0)
        preview = _OutfitPreviewFrame(self._outfit, media_url_resolver, media_loader)
        preview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        cover_layout.addWidget(preview, 0, 0)
        if self._outfit.get("is_favorite"):
            badge = QFrame()
            badge.setObjectName("favoriteBadge")
            badge_layout = QVBoxLayout(badge)
            badge_layout.setContentsMargins(0, 0, 0, 0)
            badge_layout.addWidget(
                _LineIcon("heart", 12, "#a7b08a"),
                alignment=Qt.AlignmentFlag.AlignCenter,
            )
            cover_layout.addWidget(
                badge,
                0,
                0,
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
            )
        layout.addWidget(cover_wrap)

        body = QFrame()
        body.setObjectName("outfitBody")
        body.setAutoFillBackground(False)
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(13, 13, 13, 13)
        body_layout.setSpacing(11)

        heading = QHBoxLayout()
        title_group = QWidget()
        title_group.setObjectName("cardTitleGroup")
        title_group.setAutoFillBackground(False)
        title_layout = QVBoxLayout(title_group)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(0)
        name = QLabel(str(self._outfit.get("name") or "Untitled"))
        name.setObjectName("outfitName")
        name.setWordWrap(True)
        title_layout.addWidget(name)
        heading.addWidget(title_group, stretch=1)
        body_layout.addLayout(heading)

        meta = QHBoxLayout()
        meta.setSpacing(8)
        pieces = len(self._outfit.get("clothing_items") or [])
        meta_fields: list[tuple[str, str]] = [
            ("Occasion", str(self._outfit.get("occasion") or "Open")),
            ("Season", str(self._outfit.get("season") or "Any")),
        ]
        style_label = str(self._outfit.get("style_label") or "").strip()
        color_strategy = str(self._outfit.get("color_strategy") or "").strip()
        if style_label:
            meta_fields.append(("Style", style_label))
        if color_strategy:
            meta_fields.append(("Palette", color_strategy))
        meta_fields.append(("Pieces", str(pieces)))
        for label, value in meta_fields:
            meta.addWidget(self._meta_item(label, value))
        body_layout.addLayout(meta)

        actions_top = QHBoxLayout()
        actions_top.setSpacing(8)
        edit_button = QPushButton("Edit")
        edit_button.setObjectName("editButton")
        duplicate_button = QPushButton("Duplicate")
        duplicate_button.setObjectName("duplicateButton")
        edit_button.clicked.connect(lambda: self.edit_requested.emit(self._outfit))
        duplicate_button.clicked.connect(lambda: self.duplicate_requested.emit(self._outfit))
        actions_top.addWidget(edit_button, stretch=1)
        actions_top.addWidget(duplicate_button, stretch=1)
        body_layout.addLayout(actions_top)

        delete_button = QPushButton("Delete")
        delete_button.setObjectName("deleteButton")
        delete_button.clicked.connect(lambda: self.delete_requested.emit(self._outfit))
        body_layout.addWidget(delete_button)
        layout.addWidget(body)

    def _meta_item(self, label: str, value: str) -> QWidget:
        item = QFrame()
        item.setObjectName("metaChip")
        item.setAutoFillBackground(False)
        item.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(item)
        layout.setContentsMargins(10, 0, 0, 0)
        layout.setSpacing(4)
        label_widget = QLabel(label)
        label_widget.setObjectName("metaLabel")
        value_widget = QLabel(value)
        value_widget.setObjectName("metaValue")
        value_widget.setWordWrap(True)
        layout.addWidget(label_widget)
        layout.addWidget(value_widget)
        return item


class CreateOutfitDialog(QDialog):
    """Create or edit an outfit."""

    def __init__(
        self,
        categories: list[dict[str, Any]],
        clothing_items: list[dict[str, Any]],
        outfit: dict[str, Any] | None,
        media_url_resolver,
        media_loader,
        parent: QWidget,
    ) -> None:
        super().__init__(parent)
        self._categories = categories
        self._clothing_items = clothing_items
        self._outfit = outfit
        self._media_url_resolver = media_url_resolver
        self._media_loader = media_loader
        self._selector_buttons: dict[str, _ClothingSelectorCard] = {}
        self.setObjectName("outfitDialog")
        self.setWindowTitle("Edit outfit" if outfit else "Create outfit")
        self.setMinimumWidth(960)
        self.setMaximumWidth(1160)
        self.setMaximumHeight(900)
        self.setStyleSheet(_qss())
        self._build()
        self._populate()

    def payload(self) -> tuple[dict[str, Any], list[str]]:
        selected_items = [
            item
            for item in self._clothing_items
            if item.get("id") is not None and str(item["id"]) in self._selected_ids()
        ]
        image_path = None
        for item in selected_items:
            if item.get("image_path"):
                image_path = item["image_path"]
                break
        if image_path is None and self._outfit:
            image_path = self._outfit.get("image_path")

        return (
            {
                "name": self._name_input.text().strip(),
                "description": _normalize_optional(self._notes_input.toPlainText()),
                "season": self._season_combo.currentData() or None,
                "occasion": self._occasion_combo.currentData() or None,
                "is_favorite": self._favorite_check.isChecked(),
                "image_path": image_path,
            },
            self._selected_ids(),
        )

    def _selected_ids(self) -> list[str]:
        return [
            item_id
            for item_id, button in self._selector_buttons.items()
            if button.isChecked()
        ]

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setObjectName("modalHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(28, 26, 28, 20)
        title_group = QWidget()
        title_layout = QVBoxLayout(title_group)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(6)
        kicker = QLabel("Refine" if self._outfit else "Compose")
        kicker.setObjectName("modalKicker")
        title = QLabel("Edit outfit" if self._outfit else "Create outfit")
        title.setObjectName("modalTitle")
        title_layout.addWidget(kicker)
        title_layout.addWidget(title)
        header_layout.addWidget(title_group, stretch=1)
        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setObjectName("modalScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        form_host = QWidget()
        form_host.setObjectName("modalForm")
        form = QVBoxLayout(form_host)
        form.setContentsMargins(28, 24, 28, 28)
        form.setSpacing(24)

        details = QGridLayout()
        details.setHorizontalSpacing(16)
        details.setVerticalSpacing(16)
        self._name_input = QLineEdit()
        self._name_input.setObjectName("modalInput")
        self._occasion_combo = self._option_combo(OCCASION_OPTIONS, "Any occasion")
        self._season_combo = self._option_combo(SEASON_OPTIONS, "Any season")
        self._favorite_check = _FavoriteControl()
        self._favorite_check.setAccessibleName("Favorite")
        self._favorite_check.setToolTip("Favorite")
        self._notes_input = QTextEdit()
        self._notes_input.setObjectName("modalTextArea")
        self._name_error = QLabel("Name is required.")
        self._name_error.setObjectName("fieldError")
        self._name_error.hide()

        details.addWidget(self._field("Name", self._name_input), 0, 0)
        details.addWidget(self._field("Occasion", self._occasion_combo), 0, 1)
        details.addWidget(self._field("Season", self._season_combo), 0, 2)
        favorite_field = QWidget()
        favorite_field.setObjectName("modalField")
        favorite_layout = QVBoxLayout(favorite_field)
        favorite_layout.setContentsMargins(0, 0, 0, 0)
        favorite_layout.setSpacing(8)
        favorite_label = QLabel("Favorite")
        favorite_label.setObjectName("modalFieldLabel")
        favorite_layout.addWidget(favorite_label)
        favorite_layout.addWidget(
            self._favorite_check,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        details.addWidget(favorite_field, 0, 3, 1, 1, Qt.AlignmentFlag.AlignBottom)
        notes_field = self._field("Notes", self._notes_input)
        details.addWidget(notes_field, 1, 0, 1, 4)
        details.addWidget(self._name_error, 2, 0, 1, 4)
        for column in range(4):
            details.setColumnStretch(column, 1)
        form.addLayout(details)

        builder = QHBoxLayout()
        builder.setSpacing(22)
        builder.addWidget(self._build_selector(), stretch=1)
        builder.addWidget(self._build_preview(), stretch=0)
        form.addLayout(builder)

        actions = QHBoxLayout()
        actions.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setObjectName("secondaryButton")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save changes" if self._outfit else "Create outfit")
        save.setObjectName("primaryButton")
        save.clicked.connect(self._accept)
        actions.addWidget(cancel)
        actions.addWidget(save)
        form.addLayout(actions)
        scroll.setWidget(form_host)
        root.addWidget(scroll)

    def _field(self, label: str, widget: QWidget) -> QWidget:
        field = QWidget()
        field.setObjectName("modalField")
        layout = QVBoxLayout(field)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        field_label = QLabel(label)
        field_label.setObjectName("modalFieldLabel")
        layout.addWidget(field_label)
        layout.addWidget(widget)
        return field

    def _option_combo(self, options: list[str], placeholder: str) -> QComboBox:
        combo = QComboBox()
        combo.setObjectName("modalInput")
        combo.addItem(placeholder, "")
        for option in options:
            combo.addItem(option, option)
        return combo

    def _build_selector(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("selectorPanel")
        panel.setMinimumWidth(0)
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        kicker = QLabel("Clothing selector")
        kicker.setObjectName("selectorKicker")
        title = QLabel("Choose pieces")
        title.setObjectName("selectorTitle")
        title_block.addWidget(kicker)
        title_block.addWidget(title)
        self._selector_count = QLabel("0 selected")
        self._selector_count.setObjectName("selectorCount")
        header.addLayout(title_block, stretch=1)
        header.addWidget(self._selector_count, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        controls = QHBoxLayout()
        controls.setSpacing(12)
        search_box = QFrame()
        search_box.setObjectName("selectorSearch")
        search_layout = QHBoxLayout(search_box)
        search_layout.setContentsMargins(16, 0, 16, 0)
        search_layout.addWidget(_LineIcon("search", 18))
        self._selector_search = QLineEdit()
        self._selector_search.setObjectName("selectorSearchInput")
        self._selector_search.setPlaceholderText("Search clothing")
        search_layout.addWidget(self._selector_search)
        self._selector_category = QComboBox()
        self._selector_category.setObjectName("selectorCategory")
        self._selector_category.addItem("All categories", "")
        for category in self._categories:
            self._selector_category.addItem(str(category["name"]), str(category["id"]))
        self._selector_season = QComboBox()
        self._selector_season.setObjectName("selectorSeason")
        self._selector_season.addItem("All seasons", "")
        for season in sorted({str(item.get("season") or "") for item in self._clothing_items if item.get("season")}):
            self._selector_season.addItem(season, season)
        controls.addWidget(search_box, stretch=1)
        controls.addWidget(self._selector_category)
        controls.addWidget(self._selector_season)
        layout.addLayout(controls)

        list_scroll = QScrollArea()
        list_scroll.setWidgetResizable(True)
        list_scroll.setFrameShape(QFrame.Shape.NoFrame)
        list_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        list_host = QWidget()
        list_host.setObjectName("selectorList")
        self._selector_host = list_host
        self._selector_grid = QGridLayout(list_host)
        self._selector_grid.setContentsMargins(0, 0, 0, 0)
        self._selector_grid.setHorizontalSpacing(10)
        self._selector_grid.setVerticalSpacing(10)
        list_scroll.setWidget(list_host)
        list_scroll.setMinimumHeight(280)
        layout.addWidget(list_scroll, stretch=1)

        self._selector_search.textChanged.connect(self._refresh_selector_items)
        self._selector_category.currentIndexChanged.connect(self._refresh_selector_items)
        self._selector_season.currentIndexChanged.connect(self._refresh_selector_items)
        return panel

    def _build_preview(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("previewPanel")
        panel.setMinimumWidth(300)
        panel.setMaximumWidth(340)
        panel.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        kicker = QLabel("Live preview")
        kicker.setObjectName("previewKicker")
        title = QLabel("Styled look")
        title.setObjectName("previewTitle")
        title_block.addWidget(kicker)
        title_block.addWidget(title)
        self._preview_count = QLabel("0 pieces")
        self._preview_count.setObjectName("previewCount")
        header.addLayout(title_block, stretch=1)
        header.addWidget(self._preview_count, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        slots_host = QWidget()
        slots_host.setObjectName("previewSlots")
        self._preview_layout = QVBoxLayout(slots_host)
        self._preview_layout.setContentsMargins(0, 0, 0, 0)
        self._preview_layout.setSpacing(10)
        scroll.setWidget(slots_host)
        layout.addWidget(scroll, stretch=1)
        return panel

    def _populate(self) -> None:
        if self._outfit:
            self._name_input.setText(str(self._outfit.get("name") or ""))
            self._notes_input.setPlainText(str(self._outfit.get("description") or ""))
            self._favorite_check.setChecked(bool(self._outfit.get("is_favorite")))
            self._set_combo_value(self._occasion_combo, self._outfit.get("occasion"))
            self._set_combo_value(self._season_combo, self._outfit.get("season"))
            selected = {str(item["id"]) for item in self._outfit.get("clothing_items") or []}
        else:
            selected = set()
        self._refresh_selector_items(selected_ids=selected)

    def _set_combo_value(self, combo: QComboBox, value: Any) -> None:
        if not value:
            combo.setCurrentIndex(0)
            return
        index = combo.findData(str(value))
        combo.setCurrentIndex(index if index >= 0 else 0)

    def _selector_columns(self) -> int:
        width = self._selector_host.width() if hasattr(self, "_selector_host") else 0
        if width <= 0:
            return 3
        return max(2, min(4, width // 148))

    def _clear_grid(self, layout: QGridLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _clear_layout(self, layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _refresh_selector_items(self, selected_ids: set[str] | None = None) -> None:
        if selected_ids is None:
            selected_ids = set(self._selected_ids())
        self._clear_grid(self._selector_grid)
        self._selector_buttons.clear()

        search = self._selector_search.text().strip().lower()
        category_id = self._selector_category.currentData() or ""
        season = self._selector_season.currentData() or ""
        cards: list[_ClothingSelectorCard] = []

        for clothing_item in self._clothing_items:
            if clothing_item.get("id") is None:
                continue
            searchable = " ".join(
                str(clothing_item.get(key) or "")
                for key in ["name", "brand", "category_name", "color"]
            ).lower()
            if search and search not in searchable:
                continue
            if category_id and str(clothing_item.get("category_id") or "") != str(category_id):
                continue
            if season and str(clothing_item.get("season") or "") != str(season):
                continue

            item_id = str(clothing_item["id"])
            card = _ClothingSelectorCard(
                clothing_item,
                self._media_url_resolver,
                self._media_loader,
            )
            card.setChecked(item_id in selected_ids)
            card.clicked.connect(self._update_preview)
            self._selector_buttons[item_id] = card
            cards.append(card)

        columns = self._selector_columns()
        for index, card in enumerate(cards):
            self._selector_grid.addWidget(card, index // columns, index % columns)
        for column in range(columns):
            self._selector_grid.setColumnStretch(column, 1)

        if not cards:
            empty = QLabel("No clothing matches these filters.")
            empty.setObjectName("previewPlaceholder")
            self._selector_grid.addWidget(empty, 0, 0, 1, columns)

        self._update_preview()

    def _update_preview(self) -> None:
        self._clear_layout(self._preview_layout)

        selected_items = [
            item
            for item in self._clothing_items
            if item.get("id") is not None and str(item["id"]) in self._selected_ids()
        ]
        self._selector_count.setText(f"{len(selected_items)} selected")
        self._preview_count.setText(f"{len(selected_items)} pieces")

        for slot in PREVIEW_SLOTS:
            slot_frame = QFrame()
            slot_frame.setObjectName("previewSlot")
            slot_layout = QVBoxLayout(slot_frame)
            slot_layout.setContentsMargins(12, 10, 12, 10)
            slot_layout.setSpacing(8)
            slot_label = QLabel(slot)
            slot_label.setObjectName("previewSlotLabel")
            slot_layout.addWidget(slot_label)

            slot_items = [item for item in selected_items if _preview_slot(item) == slot]
            if not slot_items:
                placeholder = QLabel("Awaiting piece")
                placeholder.setObjectName("previewPlaceholder")
                slot_layout.addWidget(placeholder)
            else:
                for item in slot_items:
                    row_widget = QWidget()
                    row = QHBoxLayout(row_widget)
                    row.setContentsMargins(0, 0, 0, 0)
                    row.setSpacing(10)
                    thumb = _ClothingImageFrame(
                        item.get("image_path"),
                        self._media_url_resolver,
                        self._media_loader,
                        padding=4,
                    )
                    thumb.setFixedSize(44, 44)
                    name = QLabel(str(item.get("name") or "Untitled"))
                    name.setObjectName("previewItemName")
                    remove = QPushButton("×")
                    remove.setObjectName("previewRemoveButton")
                    item_id = str(item["id"])
                    remove.clicked.connect(
                        lambda _checked=False, iid=item_id: self._remove_item(iid)
                    )
                    row.addWidget(thumb)
                    row.addWidget(name, stretch=1)
                    row.addWidget(remove)
                    slot_layout.addWidget(row_widget)
            self._preview_layout.addWidget(slot_frame)

    def _remove_item(self, item_id: str) -> None:
        button = self._selector_buttons.get(item_id)
        if button is not None:
            button.setChecked(False)
        self._update_preview()

    def _accept(self) -> None:
        if not self._name_input.text().strip():
            self._name_error.show()
            return
        self._name_error.hide()
        self.accept()


class DeleteOutfitDialog(QDialog):
    """Confirm outfit deletion."""

    def __init__(self, outfit: dict[str, Any], parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("deleteDialog")
        self.setWindowTitle("Delete outfit")
        self.setFixedWidth(460)
        self.setStyleSheet(_qss())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(18)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_wrap = QFrame()
        icon_wrap.setObjectName("deleteIconWrap")
        icon_layout = QVBoxLayout(icon_wrap)
        icon_layout.addWidget(_LineIcon("spark", 26, "#d4a35f"), alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_wrap, alignment=Qt.AlignmentFlag.AlignCenter)

        title = QLabel("Delete this outfit?")
        title.setObjectName("deleteTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body = QLabel(f"{outfit.get('name', 'This outfit')} will be permanently removed from your styled looks.")
        body.setObjectName("deleteBody")
        body.setWordWrap(True)
        body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addWidget(body)

        actions = QHBoxLayout()
        actions.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.setObjectName("secondaryButton")
        cancel.clicked.connect(self.reject)
        confirm = QPushButton("Delete")
        confirm.setObjectName("dangerButton")
        confirm.clicked.connect(self.accept)
        actions.addWidget(cancel)
        actions.addWidget(confirm)
        layout.addLayout(actions)


class OutfitsView(BaseView):
    """Complete desktop outfits screen."""

    route_name = "outfits"
    page_title = "Outfits"

    search_changed = Signal(str)
    filters_changed = Signal()
    create_requested = Signal()
    edit_requested = Signal(object)
    delete_requested = Signal(object)
    duplicate_requested = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self._categories: list[dict[str, Any]] = []
        self._clothing_items: list[dict[str, Any]] = []
        self._cards: list[OutfitCard] = []
        self._total = 0
        self._media_url_resolver = lambda path: None
        self._media_loader = lambda url: b""
        self._is_loading = False

        self.setObjectName("outfitsView")
        self.setStyleSheet(_qss())

        self._search_input = QLineEdit()
        self._filter_button = _IconButton("sliders", "Toggle outfit filters")
        self._sort_combo = QComboBox()
        self._sort_combo.setObjectName("toolbarSelect")
        self._sort_combo.setMinimumWidth(140)
        self._sort_combo.addItem("Newest", "newest")
        self._sort_combo.addItem("Oldest", "oldest")
        self._sort_combo.addItem("Alphabetical", "alphabetical")
        self._create_button = QPushButton("Create outfit")
        self._create_button.setObjectName("primaryButton")
        self._filters_panel = self._build_filters_panel()
        self._error_banner = QLabel()
        self._error_banner.setObjectName("errorBanner")
        self._loading_state = self._build_loading_state()
        self._empty_state = self._build_empty_state()
        self._grid_host = QWidget()
        self._grid = QGridLayout(self._grid_host)
        self._grid.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
        )

        self._build()
        self._connect_events()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_filters_layout()
        self._reflow_grid()
        if hasattr(self, "_title_label"):
            title_size = 42 if self.width() < 760 else 54 if self.width() < 1120 else 62
            self._title_label.setStyleSheet(f"font-size: {title_size}px; line-height: 0.95;")

    def set_reference_data(
        self,
        categories: list[dict[str, Any]],
        clothing_items: list[dict[str, Any]],
    ) -> None:
        self._categories = categories
        self._clothing_items = clothing_items

    def current_filters(self) -> dict[str, Any]:
        return {
            "season": self._season_filter.currentData() or "",
            "occasion": self._occasion_filter.currentData() or "",
            "favorites_only": self._favorite_filter.isChecked(),
            "sort": self._sort_combo.currentData() or "newest",
        }

    def search_text(self) -> str:
        return self._search_input.text()

    def set_loading(self, is_loading: bool) -> None:
        self._is_loading = is_loading
        self._loading_state.setVisible(is_loading)
        self._create_button.setDisabled(is_loading)
        if is_loading:
            self._empty_state.hide()
            self._grid_host.hide()

    def show_error(self, message: str) -> None:
        self._error_banner.setText(message)
        self._error_banner.show()

    def clear_error(self) -> None:
        self._error_banner.clear()
        self._error_banner.hide()

    def render_outfits(
        self,
        outfits: list[dict[str, Any]],
        media_url_resolver,
        media_loader,
    ) -> None:
        self._media_url_resolver = media_url_resolver
        self._media_loader = media_loader
        self._clear_cards()

        if not outfits:
            if self._has_active_filters():
                self._empty_title.setText("No outfits match your edit")
                self._empty_body.setText("Ease the filters and let another look surface.")
            else:
                self._empty_title.setText("No outfits yet")
                self._empty_body.setText(
                    "Compose your first look from pieces already in the wardrobe."
                )
            self._grid_host.hide()
            self._empty_state.show()
            return

        self._empty_state.hide()
        self._grid_host.show()
        self._cards = [
            OutfitCard(
                _enrich_outfit(outfit, self._clothing_items),
                media_url_resolver,
                media_loader,
            )
            for outfit in outfits
        ]
        for card in self._cards:
            card.edit_requested.connect(self.edit_requested.emit)
            card.duplicate_requested.connect(self.duplicate_requested.emit)
            card.delete_requested.connect(self.delete_requested.emit)
        self._reflow_grid()

    def open_outfit_dialog(
        self,
        categories: list[dict[str, Any]],
        clothing_items: list[dict[str, Any]],
        outfit: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], list[str]] | None:
        dialog = CreateOutfitDialog(
            categories,
            clothing_items,
            outfit,
            self._media_url_resolver,
            self._media_loader,
            self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.payload()

    def confirm_delete(self, outfit: dict[str, Any]) -> bool:
        dialog = DeleteOutfitDialog(outfit, self)
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("outfitsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(scroll)

        page = QWidget()
        page.setObjectName("outfitsPage")
        scroll.setWidget(page)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        page_layout.addLayout(self._build_toolbar())
        page_layout.addWidget(self._filters_panel)
        page_layout.addWidget(self._error_banner)
        page_layout.addWidget(self._loading_state)
        self._grid_host.setObjectName("outfitsGrid")
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(14)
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
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        title_layout = QVBoxLayout(title_group)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(6)
        kicker = QLabel("Outfits")
        kicker.setObjectName("outfitsKicker")
        title = QLabel("Styled looks")
        title.setObjectName("outfitsTitle")
        title.setWordWrap(True)
        title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._title_label = title
        title_layout.addWidget(kicker)
        title_layout.addWidget(title)
        header.addWidget(title_group)

        controls = QWidget()
        controls.setObjectName("outfitsControls")
        controls.setFixedHeight(52)
        controls.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        controls_layout = QHBoxLayout(controls)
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
        self._search_input.setObjectName("outfitsSearchInput")
        self._search_input.setPlaceholderText("Search looks, moods...")
        search_layout.addWidget(_LineIcon("search", 20))
        search_layout.addWidget(self._search_input)

        self._create_button.setFixedHeight(48)
        self._create_button.setMinimumWidth(170)
        controls_layout.addWidget(search_box, stretch=1)
        controls_layout.addWidget(self._filter_button)
        controls_layout.addWidget(self._sort_combo)
        controls_layout.addWidget(self._create_button)
        header.addWidget(controls)
        return header

    def _build_filters_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("filtersPanel")
        self._filters_layout = QGridLayout(panel)
        self._filters_layout.setContentsMargins(18, 18, 18, 18)
        self._filters_layout.setHorizontalSpacing(12)
        self._filters_layout.setVerticalSpacing(12)

        self._season_filter = self._filter_combo("All seasons")
        for season in FILTER_SEASON_OPTIONS:
            self._season_filter.addItem(season, season)
        self._occasion_filter = self._filter_combo("All occasions")
        for occasion in OCCASION_OPTIONS:
            self._occasion_filter.addItem(occasion, occasion)
        self._favorite_filter = _FavoriteControl("Favorites only")
        clear_button = QPushButton("Clear filters")
        clear_button.setObjectName("clearButton")
        clear_button.clicked.connect(self._clear_filters)

        self._season_field = self._filter_field("Season", self._season_filter)
        self._occasion_field = self._filter_field("Occasion", self._occasion_filter)
        self._favorite_field = self._filter_action(self._favorite_filter)
        self._clear_field = self._filter_action(clear_button)

        self._filters_layout.addWidget(self._season_field, 0, 0)
        self._filters_layout.addWidget(self._occasion_field, 0, 1)
        self._filters_layout.addWidget(self._favorite_field, 0, 2)
        self._filters_layout.addWidget(self._clear_field, 0, 3)
        return panel

    def _filter_combo(self, placeholder: str) -> QComboBox:
        combo = QComboBox()
        combo.setObjectName("filterSelect")
        combo.addItem(placeholder, "")
        return combo

    def _filter_field(self, label: str, widget: QWidget) -> QWidget:
        field = QWidget()
        field.setObjectName("filterField")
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
        layout = QVBoxLayout(field)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        layout.addWidget(QLabel(""))
        layout.addWidget(widget)
        return field

    def _build_loading_state(self) -> QWidget:
        host = QWidget()
        host.setObjectName("skeletonGrid")
        grid = QGridLayout(host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        for index in range(8):
            card = QFrame()
            card.setObjectName("skeletonCard")
            card.setMinimumWidth(240)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(0, 0, 0, 0)
            cover = QFrame()
            cover.setObjectName("skeletonCover")
            cover.setMinimumHeight(182)
            body = QFrame()
            body_layout = QVBoxLayout(body)
            body_layout.setContentsMargins(13, 13, 13, 13)
            body_layout.setSpacing(9)
            for name in ["skeletonLineLarge", "skeletonLineSmall", "skeletonMeta"]:
                line = QFrame()
                line.setObjectName(name)
                body_layout.addWidget(line)
            card_layout.addWidget(cover)
            card_layout.addWidget(body)
            grid.addWidget(card, index // 4, index % 4)
        return host

    def _build_empty_state(self) -> QWidget:
        empty = QFrame()
        empty.setObjectName("emptyState")
        layout = QVBoxLayout(empty)
        layout.setContentsMargins(24, 72, 24, 72)
        layout.setSpacing(18)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(_LineIcon("spark", 72), alignment=Qt.AlignmentFlag.AlignCenter)
        self._empty_title = QLabel("No outfits yet")
        self._empty_title.setObjectName("emptyTitle")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_body = QLabel(
            "Compose your first look from pieces already in the wardrobe."
        )
        self._empty_body.setObjectName("emptyBody")
        self._empty_body.setWordWrap(True)
        self._empty_body.setAlignment(Qt.AlignmentFlag.AlignCenter)
        button = QPushButton("+  Create your first outfit")
        button.setObjectName("emptyButton")
        button.clicked.connect(self.create_requested.emit)
        layout.addWidget(self._empty_title)
        layout.addWidget(self._empty_body)
        layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)
        return empty

    def _connect_events(self) -> None:
        self._search_input.textChanged.connect(self.search_changed.emit)
        self._sort_combo.currentIndexChanged.connect(lambda _index: self.filters_changed.emit())
        self._season_filter.currentIndexChanged.connect(lambda _index: self.filters_changed.emit())
        self._occasion_filter.currentIndexChanged.connect(lambda _index: self.filters_changed.emit())
        self._favorite_filter.toggled.connect(lambda _checked: self.filters_changed.emit())
        self._filter_button.clicked.connect(
            lambda: self._filters_panel.setVisible(not self._filters_panel.isVisible())
        )
        self._create_button.clicked.connect(self.create_requested.emit)

    def _clear_filters(self) -> None:
        self._search_input.clear()
        for combo in [self._season_filter, self._occasion_filter, self._sort_combo]:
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

        grid_gap = 14
        card_target_width = 240
        available_width = self._grid_host.width()
        if available_width <= 0:
            available_width = max(card_target_width, self.width() - 8)
        columns = _responsive_grid_columns(
            available_width,
            min_card_width=card_target_width,
            gap=grid_gap,
            max_columns=10,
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
        elif self.width() < 860:
            columns = 2
        else:
            columns = 4

        field_widgets = [
            self._season_field,
            self._occasion_field,
            self._favorite_field,
            self._clear_field,
        ]
        while self._filters_layout.count():
            item = self._filters_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                self._filters_layout.removeWidget(widget)

        for index, widget in enumerate(field_widgets):
            self._filters_layout.addWidget(widget, index // columns, index % columns)
        for column in range(columns):
            self._filters_layout.setColumnStretch(column, 1)

    def _has_active_filters(self) -> bool:
        return (
            bool(self._search_input.text().strip())
            or bool(self._season_filter.currentData())
            or bool(self._occasion_filter.currentData())
            or self._favorite_filter.isChecked()
        )
