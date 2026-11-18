"""Tests for global Assorté application icon configuration."""

from __future__ import annotations

import sys

import pytest
from PySide6.QtWidgets import QApplication

from shared.app_icon import (
    APP_ICON_ICNS,
    APP_ICON_ICO,
    APP_ICON_PNG,
    APPLICATION_NAME,
    application_icon,
    apply_window_icon,
    configure_application,
    resolve_app_icon_path,
)


@pytest.fixture(scope="module")
def qt_application(qapp: QApplication) -> QApplication:
    return qapp


def test_app_icon_assets_exist() -> None:
    assert APP_ICON_PNG.exists()
    assert APP_ICON_ICO.exists()
    if sys.platform == "darwin":
        assert APP_ICON_ICNS.exists()


def test_app_icon_png_is_square_with_safe_zone() -> None:
    """Normalized app icon should be square for consistent OS scaling."""
    from PIL import Image

    image = Image.open(APP_ICON_PNG)
    assert image.width == image.height
    assert image.width >= 256


def test_resolve_app_icon_path_prefers_platform_asset() -> None:
    icon_path = resolve_app_icon_path()
    assert icon_path is not None
    if sys.platform == "darwin":
        assert icon_path.suffix == ".icns"
    elif sys.platform == "win32":
        assert icon_path.suffix == ".ico"
    else:
        assert icon_path.suffix == ".png"


def test_configure_application_sets_metadata_and_icon(qt_application: QApplication) -> None:
    configure_application(qt_application)

    assert qt_application.applicationName() == APPLICATION_NAME
    assert qt_application.applicationDisplayName() == APPLICATION_NAME
    assert not qt_application.windowIcon().isNull()
    assert not application_icon().isNull()


def test_apply_window_icon_sets_top_level_window_icon(qt_application: QApplication) -> None:
    from PySide6.QtWidgets import QWidget

    configure_application(qt_application)
    window = QWidget()
    apply_window_icon(window)
    assert not window.windowIcon().isNull()
