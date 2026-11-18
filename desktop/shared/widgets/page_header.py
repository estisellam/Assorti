"""Reusable desktop page header."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from shared.theme import Colors, Fonts


class PageHeader(QWidget):
    """Consistent page header for desktop modules."""

    def __init__(self, title: str, subtitle: str = "") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.title_label = QLabel(title)
        self.subtitle_label = QLabel(subtitle)
        self.title_label.setStyleSheet(
            f"font-size: {Fonts.TITLE_SIZE}px; color: {Colors.TEXT_PRIMARY};"
        )
        self.subtitle_label.setStyleSheet(f"color: {Colors.TEXT_SECONDARY};")
        layout.addWidget(self.title_label)
        if subtitle:
            layout.addWidget(self.subtitle_label)
