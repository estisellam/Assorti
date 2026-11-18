"""HTTP client for communicating with the Assorti backend API."""

import httpx


class ApiClient:
    """Thin wrapper around httpx for backend API communication."""

    def __init__(self, base_url: str, timeout: float = 30.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(base_url=self._base_url, timeout=timeout)

    @property
    def base_url(self) -> str:
        """Return the configured API base URL."""
        return self._base_url

    def close(self) -> None:
        """Close the underlying HTTP client."""
        self._client.close()
