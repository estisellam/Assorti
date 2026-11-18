"""Register presenter for the desktop MVP module."""

from __future__ import annotations

from collections.abc import Callable

from core.api_client import ApiClientError
from core.auth_session import AuthSession
from modules.auth.model import LoginModel
from modules.auth.register_view import RegisterView
from shared.base import BasePresenter


class RegisterPresenter(BasePresenter[RegisterView, LoginModel]):
    """Coordinate register view events, model calls, and post-registration login."""

    def __init__(
        self,
        view: RegisterView,
        model: LoginModel,
        session: AuthSession,
        on_authenticated: Callable[[], None],
        on_sign_in_requested: Callable[[], None],
    ) -> None:
        super().__init__(view, model)
        self._session = session
        self._on_authenticated = on_authenticated
        self._on_sign_in_requested = on_sign_in_requested
        self.view.register_requested.connect(self._handle_register_requested)
        self.view.sign_in_requested.connect(self._on_sign_in_requested)

    def _handle_register_requested(
        self,
        display_name: str,
        email: str,
        password: str,
        confirm_password: str,
    ) -> None:
        self.view.clear_error()

        normalized_name = display_name.strip()
        normalized_email = email.strip()

        if not normalized_name:
            self.view.show_error("Name is required.")
            return

        if not normalized_email:
            self.view.show_error("Email is required.")
            return

        if not password:
            self.view.show_error("Password is required.")
            return

        if len(password) < 8:
            self.view.show_error("Password must be at least 8 characters.")
            return

        if password != confirm_password:
            self.view.show_error("Passwords do not match.")
            return

        self.view.set_loading(True)
        try:
            user = self.model.register(
                email=normalized_email,
                password=password,
                display_name=normalized_name,
            )
            result = self.model.login(email=normalized_email, password=password)
        except ApiClientError as exc:
            self.view.show_error(str(exc))
        finally:
            self.view.set_loading(False)

        if "result" not in locals():
            return

        self._session.set_authenticated(
            access_token=result.access_token,
            current_user={
                "email": user.get("email", normalized_email),
                "display_name": user.get("display_name", normalized_name),
            },
        )
        self._on_authenticated()
