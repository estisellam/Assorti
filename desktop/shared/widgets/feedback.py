"""Reusable desktop feedback widgets."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QProgressBar

from shared.theme import Colors


class LoadingSpinner(QProgressBar):
    """Indeterminate loading indicator."""

    def __init__(self) -> None:
        super().__init__()
        self.setRange(0, 0)
        self.hide()


class ErrorBanner(QLabel):
    """Reusable error banner."""

    def __init__(self) -> None:
        super().__init__()
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.setStyleSheet(
            f"""
            QLabel {{
                padding: 10px 12px;
                border: 1px solid rgba(201, 92, 92, 0.42);
                border-radius: 8px;
                background: rgba(201, 92, 92, 0.12);
                color: {Colors.ERROR};
            }}
            """
        )
        self.hide()

    def show_message(self, message: str) -> None:
        """Show an error message."""
        self.setText(message)
        self.show()

    def clear_message(self) -> None:
        """Clear and hide the error message."""
        self.clear()
        self.hide()
