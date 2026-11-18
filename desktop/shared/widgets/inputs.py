"""Reusable desktop text inputs."""

from __future__ import annotations

from PySide6.QtWidgets import QLineEdit

from shared.theme import Colors


class TextInput(QLineEdit):
    """Standard desktop text input."""

    def __init__(self, placeholder: str = "") -> None:
        super().__init__()
        self.setPlaceholderText(placeholder)
        self.setStyleSheet(f"selection-background-color: {Colors.OLIVE};")


class PasswordInput(TextInput):
    """Standard desktop password input."""

    def __init__(self, placeholder: str = "") -> None:
        super().__init__(placeholder)
        self.setEchoMode(QLineEdit.EchoMode.Password)
