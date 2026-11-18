"""Wardrobe desktop model."""

from pathlib import Path
from typing import Any

from core.api_client import ApiClient
from core.auth_session import AuthSession
from shared.base import BaseModel


class WardrobeModel(BaseModel):
    """Load and mutate wardrobe data through the existing backend API."""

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

    def count_outfits(self) -> int:
        """Return the total number of outfits for the authenticated user."""
        response = self._api_client.get(
            "/outfits",
            access_token=self._access_token(),
        )
        return int(response.get("total", len(response.get("items", []))))

    def list_items(self, filters: dict[str, Any]) -> list[dict[str, Any]]:
        """Return clothing items for the authenticated user."""
        params = {
            "category": filters.get("category_id") or None,
            "season": filters.get("season") or None,
            "occasion": filters.get("occasion") or None,
            "color": filters.get("color") or None,
            "favorites_only": filters.get("favorites_only") or None,
            "sort": filters.get("sort") or "newest",
        }
        response = self._api_client.get(
            "/clothing-items",
            params={key: value for key, value in params.items() if value is not None},
            access_token=self._access_token(),
        )
        return list(response.get("items", []))

    def get_item(self, item_id: str) -> dict[str, Any]:
        """Return a single clothing item."""
        return self._api_client.get(
            f"/clothing-items/{item_id}",
            access_token=self._access_token(),
        )

    def create_item(
        self,
        payload: dict[str, Any],
        image_path: Path | None = None,
    ) -> dict[str, Any]:
        """Create a clothing item and optionally upload its image."""
        item = self._api_client.post(
            "/clothing-items",
            payload,
            access_token=self._access_token(),
        )
        if image_path is not None:
            item = self.upload_item_image(str(item["id"]), image_path)
        return item

    def update_item(
        self,
        item_id: str,
        payload: dict[str, Any],
        image_path: Path | None = None,
    ) -> dict[str, Any]:
        """Update a clothing item and optionally replace its image."""
        item = self._api_client.put(
            f"/clothing-items/{item_id}",
            payload,
            access_token=self._access_token(),
        )
        if image_path is not None:
            item = self.upload_item_image(item_id, image_path)
        return item

    def delete_item(self, item_id: str) -> None:
        """Delete a clothing item."""
        self._api_client.delete(
            f"/clothing-items/{item_id}",
            access_token=self._access_token(),
        )

    def upload_item_image(self, item_id: str, image_path: Path) -> dict[str, Any]:
        """Upload or replace a clothing item image."""
        return self._api_client.upload(
            f"/clothing-items/{item_id}/image",
            "image",
            image_path,
            access_token=self._access_token(),
        )

    def update_fashion_metadata(
        self,
        item_id: str,
        fashion_metadata: dict[str, Any],
    ) -> dict[str, Any]:
        """Save reviewed fashion metadata for a clothing item."""
        return self._api_client.put(
            f"/clothing-items/{item_id}/fashion-metadata",
            {"fashion_metadata": fashion_metadata},
            access_token=self._access_token(),
        )

    def reanalyze_item(self, item_id: str) -> dict[str, Any]:
        """Re-run garment analysis for a clothing item."""
        return self._api_client.post(
            f"/clothing-items/{item_id}/reanalyze",
            {},
            access_token=self._access_token(),
        )

    def resolve_media_url(self, path: str | None) -> str | None:
        """Resolve backend media paths for display."""
        return self._api_client.media_url(path)

    def load_media(self, url: str) -> bytes:
        """Load image bytes for a clothing card."""
        return self._api_client.get_bytes(url)

    def _access_token(self) -> str:
        if self._session.access_token is None:
            raise RuntimeError("Desktop session is not authenticated.")
        return self._session.access_token
