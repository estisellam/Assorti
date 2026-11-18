"""Reusable httpx API client for the desktop application."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from urllib.parse import urljoin
from typing import Any
import json

import httpx

DEFAULT_TIMEOUT = 30.0
AI_REQUEST_TIMEOUT = 120.0
AUTH_REQUEST_TIMEOUT = 90.0


class ApiClientError(Exception):
    """Raised when the backend API request fails."""


class SessionExpiredError(ApiClientError):
    """Raised when an authenticated request is rejected by the backend."""


class ApiClient:
    """Small desktop API client for the existing FastAPI backend."""

    def __init__(
        self,
        base_url: str,
        timeout: float = DEFAULT_TIMEOUT,
        *,
        on_authentication_failure: Callable[[], None] | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(base_url=self._base_url, timeout=timeout)
        self._on_authentication_failure = on_authentication_failure

    @property
    def base_url(self) -> str:
        """Return the configured API base URL."""
        return self._base_url

    def login(self, email: str, password: str) -> dict[str, Any]:
        """Authenticate against the existing FastAPI login endpoint."""
        return self.post(
            "/auth/login",
            {
                "email": email,
                "password": password,
            },
            timeout=AUTH_REQUEST_TIMEOUT,
        )

    def register(
        self,
        email: str,
        password: str,
        display_name: str,
    ) -> dict[str, Any]:
        """Create a user through the existing FastAPI register endpoint."""
        return self.post(
            "/auth/register",
            {
                "email": email,
                "password": password,
                "display_name": display_name,
            },
            timeout=AUTH_REQUEST_TIMEOUT,
        )

    def logout(self) -> None:
        """Clear client-side authentication state."""

    def reset_authentication_state(self) -> None:
        """Reserved for future client-side auth state resets."""
        return None

    def get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        access_token: str | None = None,
    ) -> dict[str, Any]:
        """Send an authenticated or anonymous GET request."""
        return self._request_json(
            "GET",
            path,
            params=params,
            access_token=access_token,
        )

    def post(
        self,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        access_token: str | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Send an authenticated or anonymous POST request."""
        return self._request_json(
            "POST",
            path,
            json=payload,
            access_token=access_token,
            timeout=timeout,
        )

    def put(
        self,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        access_token: str | None = None,
    ) -> dict[str, Any]:
        """Send an authenticated or anonymous PUT request."""
        return self._request_json("PUT", path, json=payload, access_token=access_token)

    def patch(
        self,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        access_token: str | None = None,
    ) -> dict[str, Any]:
        """Send an authenticated or anonymous PATCH request."""
        return self._request_json("PATCH", path, json=payload, access_token=access_token)

    def delete(
        self,
        path: str,
        *,
        access_token: str | None = None,
    ) -> dict[str, Any]:
        """Send an authenticated or anonymous DELETE request."""
        return self._request_json("DELETE", path, access_token=access_token)

    def upload(
        self,
        path: str,
        field_name: str,
        file_path: Path,
        *,
        access_token: str | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Send an authenticated file upload request."""
        headers = self._auth_headers(access_token)
        try:
            with file_path.open("rb") as file:
                response = self._client.post(
                    path,
                    files={field_name: (file_path.name, file)},
                    headers=headers,
                    timeout=timeout,
                )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            self._raise_api_error(exc, access_token=access_token)
        except httpx.HTTPError as exc:
            raise ApiClientError(self._transport_error_message(exc)) from exc

        return response.json() if response.content else {}

    def get_bytes(self, url: str) -> bytes:
        """Fetch binary content from an absolute URL."""
        try:
            response = self._client.get(url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ApiClientError("Unable to load media from the backend.") from exc

        return response.content

    def media_url(self, path: str | None) -> str | None:
        """Resolve a backend media path against the API origin."""
        if not path:
            return None
        if path.startswith("http://") or path.startswith("https://"):
            return path

        api_root = self._base_url.removesuffix("/api/v1")
        return urljoin(f"{api_root}/", path.lstrip("/"))

    def stream_sse(
        self,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        access_token: str | None = None,
        timeout: float | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Yield parsed SSE events from a FastAPI text/event-stream endpoint."""
        try:
            with self._client.stream(
                "POST",
                path,
                json=payload,
                headers=self._auth_headers(access_token),
                timeout=timeout or AI_REQUEST_TIMEOUT,
            ) as response:
                if response.status_code >= 400:
                    response.read()
                    response.raise_for_status()
                yield from iter_sse_events(response.iter_lines())
        except httpx.HTTPStatusError as exc:
            self._raise_api_error(exc, access_token=access_token)
        except httpx.HTTPError as exc:
            raise ApiClientError(self._transport_error_message(exc, path=path)) from exc

    def close(self) -> None:
        """Close the underlying httpx client."""
        self._client.close()

    def _request_json(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        access_token: str | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        try:
            response = self._client.request(
                method,
                path,
                json=json,
                params=params,
                headers=self._auth_headers(access_token),
                timeout=timeout,
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            self._raise_api_error(exc, access_token=access_token)
        except httpx.HTTPError as exc:
            raise ApiClientError(self._transport_error_message(exc, path=path)) from exc

        return response.json() if response.content else {}

    def _raise_api_error(
        self,
        exc: httpx.HTTPStatusError,
        *,
        access_token: str | None,
    ) -> None:
        if self._is_authentication_failure(exc.response, access_token=access_token):
            self._notify_authentication_failure()
            raise SessionExpiredError("Session expired.") from exc
        raise ApiClientError(self._extract_error_message(exc.response)) from exc

    def _notify_authentication_failure(self) -> None:
        if self._on_authentication_failure is not None:
            self._on_authentication_failure()

    @staticmethod
    def _is_authentication_failure(
        response: httpx.Response,
        *,
        access_token: str | None,
    ) -> bool:
        if access_token is None:
            return False
        if response.status_code == 401:
            return True
        message = ApiClient._extract_error_message(response).lower()
        return any(
            token in message
            for token in (
                "could not validate credentials",
                "invalid token",
                "invalid credentials",
                "unauthorized",
                "not authenticated",
            )
        )

    @staticmethod
    def _transport_error_message(exc: httpx.HTTPError, *, path: str = "") -> str:
        if isinstance(exc, httpx.TimeoutException):
            if path.startswith("/auth/"):
                return (
                    "The server did not respond in time. "
                    "The database may still be starting — wait a minute and try again."
                )
            return "The request timed out while Adèle was still working on your styling request."
        if path.startswith("/auth/"):
            return "Unable to connect to the backend. Make sure the API is running, then try again."
        return "Unable to connect to the backend API."

    @staticmethod
    def _auth_headers(access_token: str | None) -> dict[str, str]:
        if access_token is None:
            return {}
        return {"Authorization": f"Bearer {access_token}"}

    @staticmethod
    def _extract_error_message(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return "The backend returned an unexpected response."

        error = payload.get("error")
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str) and message:
                return message

        return "The request failed. Please try again."


def iter_sse_events(lines: Iterator[str]) -> Iterator[dict[str, Any]]:
    """Parse SSE `event:` / `data:` frames into `{kind, data}` dictionaries."""
    event_name = "message"
    data_lines: list[str] = []
    for raw_line in lines:
        line = raw_line.decode("utf-8") if isinstance(raw_line, bytes) else raw_line
        if line.endswith("\r"):
            line = line[:-1]
        if line == "":
            if not data_lines:
                event_name = "message"
                continue
            payload_text = "\n".join(data_lines)
            data_lines = []
            kind = event_name
            event_name = "message"
            try:
                payload: Any = json.loads(payload_text) if payload_text else {}
            except json.JSONDecodeError:
                payload = {"text": payload_text}
            yield {"kind": kind, "data": payload}
            continue
        if line.startswith(":"):
            continue
        if line.startswith("event:"):
            event_name = line[6:].strip() or "message"
            continue
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    if data_lines:
        payload_text = "\n".join(data_lines)
        try:
            payload = json.loads(payload_text) if payload_text else {}
        except json.JSONDecodeError:
            payload = {"text": payload_text}
        yield {"kind": event_name, "data": payload}
