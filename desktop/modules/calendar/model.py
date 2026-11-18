"""Calendar desktop model."""

from __future__ import annotations

from typing import Any

from core.api_client import ApiClient, SessionExpiredError
from shared.base import BaseModel


class CalendarModel(BaseModel):
    """Calendar event data access for the desktop client."""

    def __init__(self, api_client: ApiClient, session) -> None:
        self._api_client = api_client
        self._session = session

    def load_upcoming_events(self) -> list[dict[str, Any]]:
        payload = self._api_client.get(
            "/calendar-events",
            params={"upcoming": "true"},
            access_token=self._access_token(),
        )
        return list(payload.get("items", []))

    def create_event(self, event_payload: dict[str, Any]) -> dict[str, Any]:
        return self._api_client.post(
            "/calendar-events",
            event_payload,
            access_token=self._access_token(),
        )

    def update_event(
        self,
        event_id: str,
        event_payload: dict[str, Any],
    ) -> dict[str, Any]:
        return self._api_client.patch(
            f"/calendar-events/{event_id}",
            event_payload,
            access_token=self._access_token(),
        )

    def list_outfits(self) -> list[dict[str, Any]]:
        payload = self._api_client.get(
            "/outfits",
            access_token=self._access_token(),
        )
        return list(payload.get("items", []))

    def _access_token(self) -> str:
        if self._session.access_token is None:
            raise RuntimeError("Desktop session is not authenticated.")
        return self._session.access_token
