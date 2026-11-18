"""Login UI for the desktop MVP module."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from modules.auth.widgets import (
    add_header,
    build_auth_shell,
    configure_auth_window,
    create_auth_footer,
    create_button_shadow,
    create_field,
    create_form_layout,
    create_input,
    load_auth_stylesheet,
)
from shared.base import BaseView


class LoginView(BaseView):
    """PySide6 login form view."""

    login_requested = Signal(str, str)
    register_requested = Signal()
    route_name = "login"
    page_title = "Login"

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Assorté Login")
        configure_auth_window(self)

        self._email_input = create_input()
        self._password_input = create_input(password=True)
        self._error_label = QLabel()
        self._notice_label = QLabel()
        self._login_button = QPushButton("Sign in")

        self._build_ui()
        load_auth_stylesheet(self)
        self._clear_initial_focus()

        self._login_button.clicked.connect(self._emit_login_requested)
        self._password_input.returnPressed.connect(self._emit_login_requested)

    def showEvent(self, event) -> None:
        """Open without placing the cursor inside an input."""
        super().showEvent(event)
        QTimer.singleShot(0, self._clear_initial_focus)

    def show_error(self, message: str) -> None:
        """Display a login error message."""
        self.clear_notice()
        self._error_label.setText(message)
        self._error_label.show()

    def show_notice(self, message: str) -> None:
        """Display an informational login notice."""
        self.clear_error()
        self._notice_label.setText(message)
        self._notice_label.show()

    def clear_error(self) -> None:
        """Clear the login error message."""
        self._error_label.clear()
        self._error_label.hide()

    def clear_notice(self) -> None:
        """Clear the login notice message."""
        self._notice_label.clear()
        self._notice_label.hide()

    def set_loading(self, is_loading: bool) -> None:
        """Reflect the current login request state."""
        self._login_button.setDisabled(is_loading)
        self._login_button.setText("Signing in" if is_loading else "Sign in")

    def prefill_email(self, email: str) -> None:
        """Prefill the email field after registration."""
        self._email_input.setText(email)

    def _build_ui(self) -> None:
        build_auth_shell(self, self._build_login_panel())

    def _build_login_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("authPanel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        add_header(
            layout,
            title="Welcome back",
            subtitle="Sign in to curate your wardrobe.",
        )

        form = create_form_layout()
        self._notice_label.setObjectName("authNoticeBanner")
        self._notice_label.setWordWrap(True)
        self._notice_label.hide()
        form.addWidget(self._notice_label)
        self._error_label.setObjectName("authErrorBanner")
        self._error_label.setWordWrap(True)
        self._error_label.hide()
        form.addWidget(self._error_label)
        form.addWidget(create_field("Email", self._email_input, icon_name="mail"))
        form.addWidget(create_field("Password", self._password_input, icon_name="lock"))

        self._login_button.setObjectName("primaryAuthButton")
        self._login_button.setGraphicsEffect(create_button_shadow())
        form.addSpacing(10)
        form.addWidget(self._login_button)
        layout.addLayout(form)

        footer, register_link = create_auth_footer("Create account")
        layout.addWidget(footer)
        register_link.clicked.connect(self.register_requested.emit)

        return panel

    def _emit_login_requested(self) -> None:
        self.login_requested.emit(
            self._email_input.text(),
            self._password_input.text(),
        )

    def _clear_initial_focus(self) -> None:
        self._email_input.clearFocus()
        self._password_input.clearFocus()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
