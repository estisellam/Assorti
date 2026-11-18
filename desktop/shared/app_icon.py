"""Application icon configuration for the Assorté desktop client."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from shared.locale import configure_english_locale

DESKTOP_ROOT = Path(__file__).resolve().parents[1]
IMAGES_DIR = DESKTOP_ROOT / "resources" / "images"
APP_ICON_PNG = IMAGES_DIR / "app.png"
APP_ICON_ICO = IMAGES_DIR / "app.ico"
APP_ICON_ICNS = IMAGES_DIR / "app.icns"
APPLICATION_NAME = "Assorté"
_ICON_SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)


def _bundled_resource_path(relative_path: Path) -> Path:
    """Resolve a desktop resource path for dev runs and PyInstaller bundles."""
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relative_path
    return DESKTOP_ROOT / relative_path


def resolve_app_icon_path() -> Path | None:
    """Return the best platform icon asset available."""
    candidates: tuple[Path, ...]
    if sys.platform == "darwin":
        candidates = (
            _bundled_resource_path(Path("resources/images/app.icns")),
            _bundled_resource_path(Path("resources/images/app.png")),
        )
    elif sys.platform == "win32":
        candidates = (
            _bundled_resource_path(Path("resources/images/app.ico")),
            _bundled_resource_path(Path("resources/images/app.png")),
        )
    else:
        candidates = (_bundled_resource_path(Path("resources/images/app.png")),)

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def _icon_from_png(path: Path) -> QIcon:
    """Build a multi-resolution icon from a square PNG fallback."""
    base = QPixmap(str(path))
    if base.isNull():
        return QIcon()

    icon = QIcon()
    for size in _ICON_SIZES:
        icon.addPixmap(
            base.scaled(
                size,
                size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
    return icon


def application_icon() -> QIcon:
    """Load the official Assorté application icon."""
    icon_path = resolve_app_icon_path()
    if icon_path is None:
        return QIcon()

    suffix = icon_path.suffix.lower()
    if suffix == ".png":
        return _icon_from_png(icon_path)

    icon = QIcon(str(icon_path))
    if icon.isNull() and APP_ICON_PNG.exists():
        return _icon_from_png(_bundled_resource_path(Path("resources/images/app.png")))
    return icon


def apply_window_icon(window: QWidget) -> None:
    """Apply the application icon to a top-level window."""
    icon = application_icon()
    if not icon.isNull():
        window.setWindowIcon(icon)


def configure_application(application: QApplication) -> None:
    """Apply global Assorté application metadata and icon."""
    configure_english_locale(application)
    application.setApplicationName(APPLICATION_NAME)
    application.setApplicationDisplayName(APPLICATION_NAME)
    application.setOrganizationName(APPLICATION_NAME)
    application.setOrganizationDomain("assorte.app")
    if sys.platform == "linux":
        application.setDesktopFileName("assorte")

    icon = application_icon()
    if not icon.isNull():
        application.setWindowIcon(icon)
