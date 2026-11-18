"""Authentication session lifecycle for the Assorté desktop client."""

from __future__ import annotations

import logging
from collections.abc import Callable
from threading import Lock

from PySide6.QtCore import QObject, Signal

from core.auth_session import AuthSession
from core.navigation import NavigationManager

logger = logging.getLogger(__name__)

SESSION_EXPIRED_NOTICE = (
    "Your session has expired.\n\nPlease sign in again to continue."
)


class SessionLifecycleManager(QObject):
    """Coordinate sign-out, session expiry, and return to the login screen."""

    return_to_login = Signal(object)

    def __init__(
        self,
        *,
        session: AuthSession,
        on_return_to_login: Callable[[str | None], None],
    ) -> None:
        super().__init__()
        self._session = session
        self._on_return_to_login = on_return_to_login
        self._navigation: NavigationManager | None = None
        self._handling_authentication_failure = False
        self._lock = Lock()
        self.return_to_login.connect(self._handle_return_to_login)

    def set_navigation(self, navigation: NavigationManager | None) -> None:
        """Attach the active navigation manager for the authenticated shell."""
        self._navigation = navigation

    def handle_authentication_failure(self) -> None:
        """Handle an expired or invalid authenticated session."""
        with self._lock:
            if self._handling_authentication_failure:
                return
            self._handling_authentication_failure = True
        logger.info("Authentication failure detected; returning to login.")
        self.return_to_login.emit(SESSION_EXPIRED_NOTICE)

    def sign_out_confirmed(self) -> None:
        """Sign out after explicit user confirmation."""
        with self._lock:
            if self._handling_authentication_failure:
                return
            self._handling_authentication_failure = True
        logger.info("User confirmed sign out.")
        self.return_to_login.emit(None)

    def reset(self) -> None:
        """Allow future authentication failure handling after a fresh login."""
        self._handling_authentication_failure = False

    def _handle_return_to_login(self, notice: object) -> None:
        self._session.clear()
        if self._navigation is not None:
            self._navigation.reset()
        message = notice if isinstance(notice, str) else None
        self._on_return_to_login(message)
