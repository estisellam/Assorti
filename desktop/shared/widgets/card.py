"""Reusable desktop card container."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame

from shared.theme import Colors


class Card(QFrame):
    """Standard desktop card container."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("sharedCard")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(
            f"""
            QFrame#sharedCard {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #242424, stop:1 #171717);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
            }}
            """
        )
