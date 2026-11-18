"""Analytics data access for the dedicated wardrobe analytics screen."""

from __future__ import annotations

from typing import Any

from core.api_client import ApiClient, ApiClientError, SessionExpiredError
from core.auth_session import AuthSession
from modules.analytics.analytics import build_wardrobe_analytics_snapshot
from shared.base import BaseModel


class AnalyticsModel(BaseModel):
    """Load wardrobe analytics through the backend API."""

    def __init__(self, api_client: ApiClient, session: AuthSession) -> None:
        self._api_client = api_client
        self._session = session

    def load_clothing_items(self) -> list[dict[str, Any]]:
        payload = self._api_client.get("/clothing-items", access_token=self._access_token())
        return list(payload.get("items", []))

    def load_outfits(self) -> list[dict[str, Any]]:
        payload = self._api_client.get(
            "/outfits",
            params={"sort": "newest"},
            access_token=self._access_token(),
        )
        return list(payload.get("items", []))

    def load_wardrobe_analytics(self) -> dict[str, Any]:
        try:
            return self._api_client.get(
                "/wardrobe/analytics",
                access_token=self._access_token(),
            )
        except ApiClientError as exc:
            if isinstance(exc, SessionExpiredError):
                raise
            return {}

    def build_analytics_snapshot(
        self,
        *,
        clothing_items: list[dict[str, Any]],
        outfits: list[dict[str, Any]],
        analytics_payload: dict[str, Any] | None = None,
    ):
        """Derive chart datasets from wardrobe payloads."""
        return build_wardrobe_analytics_snapshot(
            clothing_items=clothing_items,
            outfits=outfits,
            analytics_payload=analytics_payload,
        )

    def _access_token(self) -> str:
        if self._session.access_token is None:
            raise RuntimeError("Desktop session is not authenticated.")
        return self._session.access_token
