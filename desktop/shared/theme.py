"""Shared desktop theme constants."""

from __future__ import annotations


class Colors:
    """Desktop color tokens."""

    BACKGROUND = "#0F0F10"
    SURFACE = "#171717"
    SURFACE_LIGHT = "#242424"
    TEXT_PRIMARY = "#F8F8F8"
    TEXT_SECONDARY = "#B9B9B9"
    BLUSH = "#E9C9CF"
    OLIVE = "#7A8462"
    SOFT_OLIVE = "#A7B08A"
    ERROR = "#C95C5C"
    WARNING = "#D4A35F"
    BORDER = "rgba(255, 255, 255, 0.08)"


class Spacing:
    """Desktop spacing tokens."""

    XS = 4
    SM = 8
    MD = 16
    LG = 24
    XL = 32


class Sizing:
    """Desktop sizing tokens."""

    WINDOW_WIDTH = 1120
    WINDOW_HEIGHT = 720
    NAV_WIDTH = 244
    CONTROL_HEIGHT = 42
    LARGE_CONTROL_HEIGHT = 52
    BORDER_RADIUS = 8


class Fonts:
    """Desktop font tokens."""

    FAMILY = "Inter, Arial"
    SERIF = "Georgia"
    TITLE_SIZE = 22
    BODY_SIZE = 13
    SMALL_SIZE = 11


def application_stylesheet() -> str:
    """Return the global Qt stylesheet for the desktop shell."""
    return f"""
    QWidget {{
        background: transparent;
        color: {Colors.TEXT_PRIMARY};
        font-family: {Fonts.FAMILY};
        font-size: {Fonts.BODY_SIZE}px;
    }}
    QMainWindow {{
        background: {Colors.BACKGROUND};
    }}
    QLabel {{
        background: transparent;
    }}
    QDialog {{
        background: {Colors.SURFACE};
        color: {Colors.TEXT_PRIMARY};
    }}
    QDialog QWidget,
    QDialog QScrollArea,
    QDialog QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QFrame#modalHeader,
    QWidget#modalForm,
    QWidget#modalActions,
    QWidget#modalField,
    QScrollArea#modalScroll {{
        background: transparent;
        border: 0;
    }}
    QFrame#modalHeader {{
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }}
    QLineEdit {{
        min-height: {Sizing.LARGE_CONTROL_HEIGHT}px;
        padding: 0 {Spacing.MD}px;
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: {Sizing.BORDER_RADIUS}px;
        background: rgba(255, 255, 255, 0.035);
        color: {Colors.TEXT_PRIMARY};
    }}
    QLineEdit:focus {{
        border: 1px solid rgba(233, 201, 207, 0.42);
        background: rgba(255, 255, 255, 0.055);
    }}
    QComboBox {{
        min-height: {Sizing.LARGE_CONTROL_HEIGHT}px;
        padding: 0 {Spacing.MD}px;
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: {Sizing.BORDER_RADIUS}px;
        background: rgba(255, 255, 255, 0.035);
        color: {Colors.TEXT_PRIMARY};
    }}
    QComboBox:focus {{
        border: 1px solid rgba(233, 201, 207, 0.42);
    }}
    QComboBox QAbstractItemView {{
        background: {Colors.SURFACE_LIGHT};
        color: {Colors.TEXT_PRIMARY};
        selection-background-color: {Colors.OLIVE};
    }}
    QCheckBox {{
        color: {Colors.TEXT_PRIMARY};
        spacing: {Spacing.SM}px;
    }}
    QScrollArea {{
        border: 0;
        background: transparent;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QScrollBar:horizontal {{
        height: 0;
        max-height: 0;
    }}
    QScrollBar:vertical {{
        background: rgba(255, 255, 255, 0.04);
        width: 10px;
    }}
    QScrollBar::handle:vertical {{
        background: rgba(167, 176, 138, 0.42);
        border-radius: 5px;
    }}
    QPushButton {{
        min-height: {Sizing.CONTROL_HEIGHT}px;
        padding: 0 {Spacing.MD}px;
        border-radius: {Sizing.BORDER_RADIUS}px;
        font-weight: 700;
    }}
    """
