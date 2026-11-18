"""Register UI for the desktop MVP module."""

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


class RegisterView(BaseView):
    """PySide6 register form view."""

    register_requested = Signal(str, str, str, str)
    sign_in_requested = Signal()
    route_name = "register"
    page_title = "Register"

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Assorté Register")
        configure_auth_window(self)

        self._name_input = create_input()
        self._email_input = create_input()
        self._password_input = create_input(password=True)
        self._confirm_input = create_input(password=True)
        self._error_label = QLabel()
        self._register_button = QPushButton("Create account")

        self._build_ui()
        load_auth_stylesheet(self)
        self._clear_initial_focus()

        self._register_button.clicked.connect(self._emit_register_requested)
        self._confirm_input.returnPressed.connect(self._emit_register_requested)

    def showEvent(self, event) -> None:
        """Open without placing the cursor inside an input."""
        super().showEvent(event)
        QTimer.singleShot(0, self._clear_initial_focus)

    def show_error(self, message: str) -> None:
        """Display a registration error message."""
        self._error_label.setText(message)
        self._error_label.show()

    def clear_error(self) -> None:
        """Clear the registration error message."""
        self._error_label.clear()
        self._error_label.hide()

    def set_loading(self, is_loading: bool) -> None:
        """Reflect the current registration request state."""
        self._register_button.setDisabled(is_loading)
        self._register_button.setText(
            "Creating account" if is_loading else "Create account"
        )

    def clear_form(self) -> None:
        """Reset all registration inputs."""
        self._name_input.clear()
        self._email_input.clear()
        self._password_input.clear()
        self._confirm_input.clear()

    def _build_ui(self) -> None:
        build_auth_shell(self, self._build_register_panel())

    def _build_register_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("authPanel")

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        add_header(
            layout,
            title="Create account",
            subtitle="Start curating your wardrobe.",
        )

        form = create_form_layout()
        self._error_label.setObjectName("authErrorBanner")
        self._error_label.setWordWrap(True)
        self._error_label.hide()
        form.addWidget(self._error_label)
        form.addWidget(create_field("Name", self._name_input, icon_name="user"))
        form.addWidget(create_field("Email", self._email_input, icon_name="mail"))
        form.addWidget(
            create_field("Password", self._password_input, icon_name="lock")
        )
        form.addWidget(
            create_field("Confirm password", self._confirm_input, icon_name="lock")
        )

        self._register_button.setObjectName("primaryAuthButton")
        self._register_button.setGraphicsEffect(create_button_shadow())
        form.addSpacing(10)
        form.addWidget(self._register_button)
        layout.addLayout(form)

        footer, sign_in_link = create_auth_footer("Already have an account")
        layout.addWidget(footer)
        sign_in_link.clicked.connect(self.sign_in_requested.emit)

        return panel

    def _emit_register_requested(self) -> None:
        self.register_requested.emit(
            self._name_input.text(),
            self._email_input.text(),
            self._password_input.text(),
            self._confirm_input.text(),
        )

    def _clear_initial_focus(self) -> None:
        for line_edit in (
            self._name_input,
            self._email_input,
            self._password_input,
            self._confirm_input,
        ):
            line_edit.clearFocus()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
