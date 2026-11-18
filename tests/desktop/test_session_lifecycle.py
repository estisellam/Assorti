"""Session lifecycle tests for the desktop client."""

from __future__ import annotations

from unittest.mock import Mock

import httpx
import pytest

from core.api_client import ApiClient, ApiClientError, SessionExpiredError
from core.auth_session import AuthSession
from core.session_lifecycle import SESSION_EXPIRED_NOTICE, SessionLifecycleManager


def _json_response(*, status_code: int, payload: dict) -> httpx.Response:
    request = httpx.Request("GET", "http://example.test/api/v1/categories")
    return httpx.Response(status_code, json=payload, request=request)


def test_authenticated_401_raises_session_expired_and_notifies_handler() -> None:
    handler = Mock()
    client = ApiClient(
        "http://example.test/api/v1",
        on_authentication_failure=handler.handle_authentication_failure,
    )
    client._client = Mock()
    client._client.request.return_value = _json_response(
        status_code=401,
        payload={"error": {"message": "Could not validate credentials."}},
    )

    with pytest.raises(SessionExpiredError):
        client.get("/categories", access_token="expired-token")

    handler.handle_authentication_failure.assert_called_once()


def test_unauthenticated_401_raises_api_client_error_without_handler() -> None:
    handler = Mock()
    client = ApiClient(
        "http://example.test/api/v1",
        on_authentication_failure=handler.handle_authentication_failure,
    )
    client._client = Mock()
    client._client.request.return_value = _json_response(
        status_code=401,
        payload={"error": {"message": "Could not validate credentials."}},
    )

    with pytest.raises(ApiClientError, match="Could not validate credentials"):
        client.post("/auth/login", {"email": "publication-user-0004@example.com", "password": "wrong"})

    handler.handle_authentication_failure.assert_not_called()


def test_session_lifecycle_sign_out_only_once(qapp) -> None:
    session = AuthSession()
    session.set_authenticated("token", {"email": "user@example.com"})
    notices: list[str | None] = []
    navigation = Mock()
    navigation.reset = Mock()

    lifecycle = SessionLifecycleManager(
        session=session,
        on_return_to_login=notices.append,
    )
    lifecycle.set_navigation(navigation)

    lifecycle.handle_authentication_failure()
    lifecycle.handle_authentication_failure()
    qapp.processEvents()

    assert notices == [SESSION_EXPIRED_NOTICE]
    navigation.reset.assert_called_once()
    assert session.access_token is None
    assert session.current_user is None


def test_session_lifecycle_manual_sign_out_clears_without_notice(qapp) -> None:
    session = AuthSession()
    session.set_authenticated("token", {"email": "user@example.com"})
    notices: list[str | None] = []
    navigation = Mock()
    navigation.reset = Mock()

    lifecycle = SessionLifecycleManager(
        session=session,
        on_return_to_login=notices.append,
    )
    lifecycle.set_navigation(navigation)
    lifecycle.sign_out_confirmed()
    qapp.processEvents()

    assert notices == [None]
    navigation.reset.assert_called_once()
    assert not session.is_authenticated()


def test_register_timeout_does_not_mention_adele() -> None:
    """Auth timeouts must not reuse the stylist timeout copy."""
    client = ApiClient("http://example.test/api/v1")
    client._client = Mock()
    client._client.request.side_effect = httpx.TimeoutException("timed out")

    with pytest.raises(ApiClientError, match="database may still be starting") as exc_info:
        client.register("publication-user-0005@example.com", "password123", "st")

    assert "Adèle" not in str(exc_info.value)
    assert "styling" not in str(exc_info.value)
