"""Reusable desktop buttons."""

from __future__ import annotations

from PySide6.QtWidgets import QPushButton

from shared.theme import Colors


class PrimaryButton(QPushButton):
    """Primary desktop action button."""

    def __init__(self, label: str) -> None:
        super().__init__(label)
        self.setStyleSheet(
            f"""
            QPushButton {{
                background: {Colors.BLUSH};
                border: 1px solid {Colors.BLUSH};
                color: #111111;
                text-transform: uppercase;
            }}
            QPushButton:hover {{
                background: #F0D7DC;
            }}
            QPushButton:disabled {{
                opacity: 0.55;
            }}
            """
        )


class SecondaryButton(QPushButton):
    """Secondary desktop action button."""

    def __init__(self, label: str) -> None:
        super().__init__(label)
        self.setStyleSheet(
            f"""
            QPushButton {{
                background: transparent;
                border: 1px solid rgba(255, 255, 255, 0.16);
                color: {Colors.TEXT_SECONDARY};
                text-transform: uppercase;
            }}
            QPushButton:hover {{
                border: 1px solid rgba(233, 201, 207, 0.32);
                color: {Colors.BLUSH};
            }}
            """
        )
