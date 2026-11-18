"""Shared auth screen widgets and layout helpers."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

AUTH_QSS_PATH = Path(__file__).with_name("auth.qss")


class AuthBackground(QWidget):
    """Paint the website-style layered auth background."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)

        rect = self.rect()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(rect, QColor("#0f0f10"))

        blush_radius = max(rect.width(), rect.height()) * 0.24
        blush = QRadialGradient(
            rect.width() * 0.5,
            rect.height() * 0.2,
            blush_radius,
        )
        blush.setColorAt(0.0, QColor(233, 201, 207, 23))
        blush.setColorAt(0.24, QColor(233, 201, 207, 0))
        blush.setColorAt(1.0, QColor(233, 201, 207, 0))
        painter.fillRect(rect, blush)

        olive_radius = max(rect.width(), rect.height()) * 0.28
        olive = QRadialGradient(
            rect.width() * 0.8,
            rect.height() * 0.8,
            olive_radius,
        )
        olive.setColorAt(0.0, QColor(122, 132, 98, 20))
        olive.setColorAt(0.28, QColor(122, 132, 98, 0))
        olive.setColorAt(1.0, QColor(122, 132, 98, 0))
        painter.fillRect(rect, olive)


class AuthInputIcon(QWidget):
    """Small painted auth input icon."""

    def __init__(self, icon_name: str) -> None:
        super().__init__()
        self._icon_name = icon_name
        self.setObjectName("authInputIcon")
        self.setFixedSize(20, 20)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#e9c9cf"), 2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if self._icon_name == "mail":
            painter.drawRoundedRect(QRectF(2.5, 5, 15, 11), 2.25, 2.25)
            painter.drawLine(QPointF(3.5, 6.5), QPointF(10, 11.5))
            painter.drawLine(QPointF(16.5, 6.5), QPointF(10, 11.5))
            return

        if self._icon_name == "lock":
            painter.drawRoundedRect(QRectF(4, 9.5, 12, 8), 2, 2)
            shackle = QPainterPath()
            shackle.moveTo(6.5, 9.5)
            shackle.lineTo(6.5, 7.5)
            shackle.cubicTo(6.5, 4.25, 13.5, 4.25, 13.5, 7.5)
            shackle.lineTo(13.5, 9.5)
            painter.drawPath(shackle)
            return

        painter.drawEllipse(QRectF(7, 4, 6, 6))
        painter.drawRoundedRect(QRectF(4.5, 13, 11, 5), 2.5, 2.5)


class AuthInputBox(QFrame):
    """Icon-leading input wrapper with focus state for QSS."""

    def __init__(self, icon_name: str, line_edit: QLineEdit) -> None:
        super().__init__()
        self.setObjectName("authInputBox")
        self.setProperty("focused", False)
        self._line_edit = line_edit
        self._line_edit.installEventFilter(self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(12)
        layout.addWidget(AuthInputIcon(icon_name))
        layout.addWidget(self._line_edit, stretch=1)

    def eventFilter(self, watched, event) -> bool:
        if watched is self._line_edit and event.type() in {
            QEvent.Type.FocusIn,
            QEvent.Type.FocusOut,
        }:
            focused = event.type() == QEvent.Type.FocusIn
            self.setProperty("focused", focused)
            self.setGraphicsEffect(
                create_focus_glow() if focused else None
            )
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()

        return super().eventFilter(watched, event)


def load_auth_stylesheet(widget: QWidget) -> None:
    """Apply the shared auth module stylesheet."""
    widget.setStyleSheet(AUTH_QSS_PATH.read_text(encoding="utf-8"))


def configure_auth_window(window: QWidget) -> None:
    """Apply shared auth window sizing and object names."""
    window.setMinimumSize(560, 640)
    window.resize(960, 720)
    window.setObjectName("authWindow")
    window.setFocusPolicy(Qt.FocusPolicy.StrongFocus)


def build_auth_shell(host: QWidget, panel: QWidget) -> QFrame:
    """Build the centered auth card shell and return the card frame."""
    root = QVBoxLayout(host)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(0)

    background = AuthBackground()
    background.setObjectName("authBackground")
    root.addWidget(background)

    background_layout = QVBoxLayout(background)
    background_layout.setContentsMargins(32, 32, 32, 32)
    background_layout.setSpacing(0)
    background_layout.addStretch(1)

    center_row = QHBoxLayout()
    center_row.setContentsMargins(0, 0, 0, 0)
    center_row.addStretch(1)

    card = QFrame()
    card.setObjectName("authCard")
    card.setMaximumWidth(460)
    card.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Maximum,
    )
    card.setGraphicsEffect(create_card_shadow())

    card_layout = QVBoxLayout(card)
    card_layout.setContentsMargins(42, 42, 42, 42)
    card_layout.setSpacing(0)

    brand = QLabel("Assorté")
    brand.setObjectName("authBrand")
    brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
    card_layout.addWidget(brand)
    card_layout.addSpacing(34)
    card_layout.addWidget(panel)

    center_row.addWidget(card, stretch=1)
    center_row.addStretch(1)

    background_layout.addLayout(center_row)
    background_layout.addStretch(1)
    return card


def create_card_shadow() -> QGraphicsDropShadowEffect:
    shadow = QGraphicsDropShadowEffect()
    shadow.setBlurRadius(100)
    shadow.setOffset(0, 34)
    shadow.setColor(QColor(0, 0, 0, 128))
    return shadow


def create_button_shadow() -> QGraphicsDropShadowEffect:
    shadow = QGraphicsDropShadowEffect()
    shadow.setBlurRadius(34)
    shadow.setOffset(0, 14)
    shadow.setColor(QColor(233, 201, 207, 41))
    return shadow


def create_focus_glow() -> QGraphicsDropShadowEffect:
    glow = QGraphicsDropShadowEffect()
    glow.setBlurRadius(8)
    glow.setOffset(0, 0)
    glow.setColor(QColor(233, 201, 207, 15))
    return glow


def create_form_layout() -> QVBoxLayout:
    layout = QVBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(18)
    return layout


def create_title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("authTitle")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label


def create_subtitle(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("authSubtitle")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label


def add_header(layout: QVBoxLayout, *, title: str, subtitle: str) -> None:
    layout.addWidget(create_title(title))
    layout.addSpacing(10)
    layout.addWidget(create_subtitle(subtitle))
    layout.addSpacing(30)


def create_field(
    label_text: str,
    input_widget: QLineEdit,
    *,
    icon_name: str,
) -> QWidget:
    field = QWidget()
    field.setObjectName("authField")
    field_layout = QVBoxLayout(field)
    field_layout.setContentsMargins(0, 0, 0, 0)
    field_layout.setSpacing(8)

    label = QLabel(label_text)
    label.setObjectName("authFieldLabel")
    field_layout.addWidget(label)
    field_layout.addWidget(AuthInputBox(icon_name, input_widget))
    return field


def create_input(*, password: bool = False) -> QLineEdit:
    line_edit = QLineEdit()
    line_edit.setObjectName("authInput")
    if password:
        line_edit.setEchoMode(QLineEdit.EchoMode.Password)
    return line_edit


def create_link_button(text: str) -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("authLink")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def create_auth_footer(link_text: str) -> tuple[QWidget, QPushButton]:
    footer = QWidget()
    footer.setObjectName("authFooter")
    layout = QVBoxLayout(footer)
    layout.setContentsMargins(0, 16, 0, 0)
    layout.setSpacing(8)

    link = create_link_button(link_text)
    layout.addWidget(link, alignment=Qt.AlignmentFlag.AlignHCenter)
    return footer, link
