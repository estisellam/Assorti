"""Login presenter for the desktop MVP module."""

from __future__ import annotations

from collections.abc import Callable

from core.api_client import ApiClientError
from core.auth_session import AuthSession
from modules.auth.model import LoginModel
from modules.auth.view import LoginView
from shared.base import BasePresenter


class LoginPresenter(BasePresenter[LoginView, LoginModel]):
    """Coordinate login view events, model calls, and auth session state."""

    def __init__(
        self,
        view: LoginView,
        model: LoginModel,
        session: AuthSession,
        on_authenticated: Callable[[], None],
    ) -> None:
        super().__init__(view, model)
        self._session = session
        self._on_authenticated = on_authenticated
        self.view.login_requested.connect(self._handle_login_requested)

    def _handle_login_requested(self, email: str, password: str) -> None:
        self.view.clear_error()

        if not email.strip():
            self.view.show_error("Email is required.")
            return

        if not password:
            self.view.show_error("Password is required.")
            return

        self.view.set_loading(True)
        try:
            result = self.model.login(email=email.strip(), password=password)
        except ApiClientError as exc:
            self.view.show_error(str(exc))
        finally:
            self.view.set_loading(False)

        if "result" not in locals():
            return

        self._session.set_authenticated(
            access_token=result.access_token,
            current_user=result.user,
        )
        self._on_authenticated()
