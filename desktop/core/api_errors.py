"""Helpers for handling API errors in the desktop client."""

from __future__ import annotations

from core.api_client import ApiClientError, SessionExpiredError

_SESSION_MESSAGES = (
    "session expired.",
    "desktop session is not authenticated.",
    "you must be signed in to use adèle.",
)


def should_surface_api_error(exc: BaseException) -> bool:
    """Return False when authentication failure is handled globally."""
    if isinstance(exc, SessionExpiredError):
        return False
    if isinstance(exc, RuntimeError):
        normalized = str(exc).strip().lower()
        if any(token in normalized for token in _SESSION_MESSAGES):
            return False
    return True


def should_surface_error_message(message: str) -> bool:
    """Return False for errors handled by the session lifecycle."""
    normalized = message.strip().lower()
    return not any(token in normalized for token in _SESSION_MESSAGES)


def user_facing_api_error_message(exc: BaseException) -> str:
    """Return a safe message for UI display."""
    if not should_surface_api_error(exc):
        return ""
    if isinstance(exc, ApiClientError):
        return str(exc)
    return str(exc)


def surface_api_error(view: object, exc: BaseException, *, method_name: str = "show_error") -> None:
    """Display an API error on a view unless session lifecycle handles it."""
    if not should_surface_api_error(exc):
        return
    message = user_facing_api_error_message(exc)
    if not message:
        return
    show_error = getattr(view, method_name, None)
    if callable(show_error):
        show_error(message)
