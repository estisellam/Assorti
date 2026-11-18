"""Phase 1 PySide6 desktop application entry point."""

from __future__ import annotations

import logging
import os
import sys
from typing import TYPE_CHECKING

from core.qt_runtime import configure_qt_plugin_environment

configure_qt_plugin_environment()

from PySide6.QtWidgets import QApplication

if TYPE_CHECKING:
    from core.api_client import ApiClient
    from core.navigation import NavigationManager
    from core.session_lifecycle import SessionLifecycleManager
    from main_window import MainWindow

DEFAULT_API_BASE_URL = "http://127.0.0.1:8000/api/v1"


class DesktopApplication:
    """Compose the desktop application objects for Phase 1."""

    def __init__(self) -> None:
        self.qt_application = QApplication(sys.argv)

        from core.api_client import ApiClient
        from core.auth_session import AuthSession
        from core.session_lifecycle import SessionLifecycleManager
        from modules.auth.model import LoginModel
        from modules.auth.presenter import LoginPresenter
        from modules.auth.register_presenter import RegisterPresenter
        from modules.auth.register_view import RegisterView
        from modules.auth.view import LoginView
        from shared.app_icon import apply_window_icon, configure_application
        from shared.theme import application_stylesheet

        configure_application(self.qt_application)
        self.qt_application.setStyleSheet(application_stylesheet())

        self.session = AuthSession()
        self.session_lifecycle = SessionLifecycleManager(
            session=self.session,
            on_return_to_login=self._return_to_login,
        )
        self.api_client = ApiClient(
            os.environ.get("API_BASE_URL", DEFAULT_API_BASE_URL),
            on_authentication_failure=self.session_lifecycle.handle_authentication_failure,
        )
        self.navigation: NavigationManager | None = None
        self.login_view = LoginView()
        self.register_view = RegisterView()
        self.login_model = LoginModel(self.api_client)
        self.login_presenter = LoginPresenter(
            view=self.login_view,
            model=self.login_model,
            session=self.session,
            on_authenticated=self._open_main_window,
        )
        self.register_presenter = RegisterPresenter(
            view=self.register_view,
            model=self.login_model,
            session=self.session,
            on_authenticated=self._open_main_window,
            on_sign_in_requested=self._show_login,
        )
        self.login_view.register_requested.connect(self._show_register)
        apply_window_icon(self.login_view)
        apply_window_icon(self.register_view)
        self.main_window: MainWindow | None = None

    def run(self) -> int:
        """Run the Qt application."""
        self.login_view.show()
        try:
            return self.qt_application.exec()
        finally:
            self.api_client.close()

    def _open_main_window(self) -> None:
        from core.navigation import NavigationManager
        from main_window import MainWindow

        self.navigation = NavigationManager()
        self.session_lifecycle.set_navigation(self.navigation)
        self.session_lifecycle.reset()
        self.main_window = MainWindow(
            self.session,
            self.navigation,
            self.api_client,
            on_sign_out_requested=self.session_lifecycle.sign_out_confirmed,
        )
        self.main_window.show()
        self.login_view.close()
        self.register_view.close()

    def _return_to_login(self, notice: str | None) -> None:
        if self.main_window is not None:
            self.main_window.close()
            self.main_window.deleteLater()
            self.main_window = None

        if self.navigation is not None:
            self.navigation.reset()
            self.navigation = None

        self.session_lifecycle.set_navigation(None)
        self.session.clear()
        self.session_lifecycle.reset()
        self.login_view.clear_error()
        self.login_view.clear_notice()
        if notice:
            self.login_view.show_notice(notice)
        self.register_view.hide()
        self.login_view.show()

    def _show_register(self) -> None:
        """Switch from login to the dedicated register screen."""
        self.login_view.hide()
        self.login_view.clear_error()
        self.login_view.clear_notice()
        self.register_view.clear_form()
        self.register_view.clear_error()
        self.register_view.show()

    def _show_login(self) -> None:
        """Switch from register back to the login screen."""
        self.register_view.hide()
        self.register_view.clear_error()
        self.login_view.clear_error()
        self.login_view.clear_notice()
        self.login_view.show()


def main() -> int:
    """Start the desktop application."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    if not configure_qt_plugin_environment():
        logging.getLogger("desktop.qt").error(
            "Assorti desktop could not initialize Qt. "
            "See the error above for the missing plugin path."
        )
        return 1
    desktop_application = DesktopApplication()
    return desktop_application.run()


if __name__ == "__main__":
    raise SystemExit(main())
