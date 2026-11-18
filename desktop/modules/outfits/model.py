"""Outfits desktop model."""

from __future__ import annotations

from typing import Any

from core.api_client import ApiClient
from core.auth_session import AuthSession
from shared.base import BaseModel


class OutfitsModel(BaseModel):
    """Load and mutate outfit data through the existing backend API."""

    def __init__(self, api_client: ApiClient, session: AuthSession) -> None:
        self._api_client = api_client
        self._session = session

    def list_categories(self) -> list[dict[str, Any]]:
        """Return categories visible to the authenticated user."""
        response = self._api_client.get(
            "/categories",
            access_token=self._access_token(),
        )
        return list(response.get("items", []))

    def list_clothing_items(self) -> list[dict[str, Any]]:
        """Return all clothing items for outfit composition."""
        response = self._api_client.get(
            "/clothing-items",
            access_token=self._access_token(),
        )
        return list(response.get("items", []))

    def list_outfits(self, filters: dict[str, Any]) -> tuple[list[dict[str, Any]], int]:
        """Return outfits for the authenticated user."""
        params = {
            "season": filters.get("season") or None,
            "occasion": filters.get("occasion") or None,
            "favorites_only": filters.get("favorites_only") or None,
            "sort": filters.get("sort") or "newest",
        }
        response = self._api_client.get(
            "/outfits",
            params={key: value for key, value in params.items() if value is not None},
            access_token=self._access_token(),
        )
        items = list(response.get("items", []))
        total = int(response.get("total", len(items)))
        return items, total

    def create_outfit(
        self,
        payload: dict[str, Any],
        clothing_item_ids: list[str],
    ) -> dict[str, Any]:
        """Create an outfit and attach selected clothing items."""
        outfit = self._api_client.post(
            "/outfits",
            payload,
            access_token=self._access_token(),
        )
        outfit_id = str(outfit["id"])
        self._sync_outfit_items(outfit_id, clothing_item_ids)
        return self.get_outfit(outfit_id)

    def update_outfit(
        self,
        outfit_id: str,
        payload: dict[str, Any],
        clothing_item_ids: list[str],
    ) -> dict[str, Any]:
        """Update an outfit and sync linked clothing items."""
        self._api_client.put(
            f"/outfits/{outfit_id}",
            payload,
            access_token=self._access_token(),
        )
        self._sync_outfit_items(outfit_id, clothing_item_ids)
        return self.get_outfit(outfit_id)

    def delete_outfit(self, outfit_id: str) -> None:
        """Delete an outfit."""
        self._api_client.delete(
            f"/outfits/{outfit_id}",
            access_token=self._access_token(),
        )

    def duplicate_outfit(self, outfit: dict[str, Any]) -> dict[str, Any]:
        """Duplicate an outfit including its linked clothing items."""
        clothing_items = list(outfit.get("clothing_items") or [])
        payload = {
            "name": f"{outfit.get('name', 'Outfit')} (Copy)",
            "description": outfit.get("description"),
            "season": outfit.get("season"),
            "occasion": outfit.get("occasion"),
            "is_favorite": bool(outfit.get("is_favorite")),
            "image_path": outfit.get("image_path"),
        }
        return self.create_outfit(
            payload,
            [str(item["id"]) for item in clothing_items],
        )

    def get_outfit(self, outfit_id: str) -> dict[str, Any]:
        """Return a single outfit with linked clothing items."""
        return self._api_client.get(
            f"/outfits/{outfit_id}",
            access_token=self._access_token(),
        )

    def resolve_media_url(self, path: str | None) -> str | None:
        """Resolve backend media paths for display."""
        return self._api_client.media_url(path)

    def load_media(self, url: str) -> bytes:
        """Load image bytes for outfit cards."""
        return self._api_client.get_bytes(url)

    def _sync_outfit_items(self, outfit_id: str, clothing_item_ids: list[str]) -> None:
        outfit = self.get_outfit(outfit_id)
        current_ids = {
            str(item["id"]) for item in list(outfit.get("clothing_items") or [])
        }
        target_ids = {str(item_id) for item_id in clothing_item_ids}

        for item_id in current_ids - target_ids:
            self._api_client.delete(
                f"/outfits/{outfit_id}/items/{item_id}",
                access_token=self._access_token(),
            )

        for item_id in target_ids - current_ids:
            self._api_client.post(
                f"/outfits/{outfit_id}/items",
                {"clothing_item_id": item_id},
                access_token=self._access_token(),
            )

    def _access_token(self) -> str:
        if self._session.access_token is None:
            raise RuntimeError("Desktop session is not authenticated.")
        return self._session.access_token
