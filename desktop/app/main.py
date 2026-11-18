"""PySide6 desktop application entry point."""

import logging
import sys

from core.qt_runtime import configure_qt_plugin_environment

configure_qt_plugin_environment()

from PySide6.QtWidgets import QApplication

from .utils.logging import setup_logging
from shared.app_icon import configure_application


def main() -> int:
    """Initialize and run the desktop application."""
    setup_logging()
    if not configure_qt_plugin_environment():
        logging.getLogger("desktop.qt").error(
            "Assorti desktop could not initialize Qt plugin paths."
        )
        return 1
    application = QApplication(sys.argv)
    configure_application(application)
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
