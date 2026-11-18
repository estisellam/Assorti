"""Reusable logo widget using the existing desktop asset."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel


LOGO_PATH = Path(__file__).resolve().parents[2] / "resources" / "images" / "logo.png"


class Logo(QLabel):
    """Display the existing Assorté logo while preserving aspect ratio."""

    def __init__(self, width: int = 150, height: int = 64) -> None:
        super().__init__()
        self._source_pixmap = QPixmap(str(LOGO_PATH))
        self.setFixedSize(width, height)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background: transparent;")
        self._update_pixmap()

    def resizeEvent(self, event) -> None:
        self._update_pixmap()
        super().resizeEvent(event)

    def _update_pixmap(self) -> None:
        if self._source_pixmap.isNull():
            self.setText("Assorté")
            return

        self.setPixmap(
            self._source_pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
