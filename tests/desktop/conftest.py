"""Shared Qt fixtures for desktop tests."""

from __future__ import annotations

import os

import pytest

_application = None


def pytest_configure() -> None:
    """Prefer the bundled PySide6 plugins and an offscreen platform in CI."""
    from core.qt_runtime import configure_qt_plugin_environment

    configure_qt_plugin_environment()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def pytest_sessionstart(session) -> None:
    """Hold one QApplication wrapper for the full pytest process."""
    global _application
    from PySide6.QtWidgets import QApplication

    _application = QApplication.instance() or QApplication([])


@pytest.fixture(scope="session")
def qapp():
    """Return the one process-wide QApplication."""
    global _application
    if _application is None:
        from PySide6.QtWidgets import QApplication
        _application = QApplication.instance() or QApplication([])
    from PySide6.QtCore import QCoreApplication, QEvent

    yield _application

    # Flush deleteLater() objects, especially QtCharts wrappers, before process teardown.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    _application.processEvents()


@pytest.fixture(autouse=True)
def _flush_qt_deferred_deletes():
    """Destroy deferred Qt objects between tests, not during interpreter shutdown."""
    yield
    if _application is not None:
        from PySide6.QtCore import QCoreApplication, QEvent

        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        _application.processEvents()
