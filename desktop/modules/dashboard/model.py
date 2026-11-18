"""Dashboard data helpers and API access."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from core.api_client import ApiClient, ApiClientError, SessionExpiredError
from core.auth_session import AuthSession
from shared.base import BaseModel


@dataclass(frozen=True)
class DashboardStats:
    """Summary statistics for the dashboard hero."""

    items: int
    outfits: int
    favorites: int
    categories: int
    favorite_category: str | None
    recently_added_name: str | None


class DashboardModel(BaseModel):
    """Load dashboard data through the backend API."""

    def __init__(self, api_client: ApiClient, session: AuthSession) -> None:
        self._api_client = api_client
        self._session = session

    @property
    def user_seed(self) -> str:
        user = self._session.current_user or {}
        return str(user.get("id") or user.get("email") or "assorte")

    def load_categories(self) -> list[dict[str, Any]]:
        payload = self._api_client.get("/categories", access_token=self._access_token())
        return list(payload.get("items", []))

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

    def load_calendar_events(self) -> list[dict[str, Any]]:
        try:
            payload = self._api_client.get(
                "/calendar-events",
                params={"upcoming": "true", "limit": 3},
                access_token=self._access_token(),
            )
        except ApiClientError as exc:
            if isinstance(exc, SessionExpiredError):
                raise
            return []
        return list(payload.get("items", []))

    def load_conversations(self) -> list[dict[str, Any]]:
        try:
            payload = self._api_client.get(
                "/stylist/conversations",
                access_token=self._access_token(),
            )
        except ApiClientError as exc:
            if isinstance(exc, SessionExpiredError):
                raise
            return []
        return list(payload.get("items", []))

    def build_category_summaries(
        self,
        categories: list[dict[str, Any]],
        clothing_items: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        summaries: list[dict[str, Any]] = []
        for category in categories:
            category_id = str(category.get("id") or "")
            matching = [
                item
                for item in clothing_items
                if str(item.get("category_id") or "") == category_id
            ]
            image_path = next(
                (item.get("image_path") for item in matching if item.get("image_path")),
                None,
            )
            summaries.append(
                {
                    "category": category,
                    "item_count": len(matching),
                    "image_path": image_path,
                }
            )
        return summaries

    def build_stats(
        self,
        categories: list[dict[str, Any]],
        clothing_items: list[dict[str, Any]],
        outfits: list[dict[str, Any]],
    ) -> DashboardStats:
        favorite_category = self._favorite_category_name(categories, clothing_items)
        recently_added = self._recently_added_item(clothing_items)
        return DashboardStats(
            items=len(clothing_items),
            outfits=len(outfits),
            favorites=sum(1 for item in clothing_items if item.get("is_favorite")),
            categories=len(categories),
            favorite_category=favorite_category,
            recently_added_name=recently_added,
        )

    @staticmethod
    def pick_inspiration_outfit(outfits: list[dict[str, Any]]) -> dict[str, Any] | None:
        if not outfits:
            return None
        return DashboardModel.sort_outfits_newest(outfits)[0]

    @staticmethod
    def sort_outfits_newest(outfits: list[dict[str, Any]]) -> list[dict[str, Any]]:
        def sort_key(outfit: dict[str, Any]) -> datetime:
            raw = str(outfit.get("created_at") or outfit.get("updated_at") or "")
            try:
                return datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except ValueError:
                return datetime.min

        return sorted(outfits, key=sort_key, reverse=True)

    @staticmethod
    def sort_recent_items(clothing_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        def sort_key(item: dict[str, Any]) -> datetime:
            raw = str(item.get("created_at") or item.get("updated_at") or "")
            try:
                return datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except ValueError:
                return datetime.min

        return sorted(clothing_items, key=sort_key, reverse=True)

    def resolve_media_url(self, path: str | None) -> str | None:
        return self._api_client.media_url(path)

    def load_media(self, url: str) -> bytes:
        return self._api_client.get_bytes(url)

    def _access_token(self) -> str:
        if self._session.access_token is None:
            raise RuntimeError("Desktop session is not authenticated.")
        return self._session.access_token

    @staticmethod
    def _favorite_category_name(
        categories: list[dict[str, Any]],
        clothing_items: list[dict[str, Any]],
    ) -> str | None:
        counts: dict[str, int] = {}
        names: dict[str, str] = {}
        for category in categories:
            category_id = str(category.get("id") or "")
            names[category_id] = str(category.get("name") or "Category")
            counts[category_id] = 0
        for item in clothing_items:
            category_id = str(item.get("category_id") or "")
            if category_id in counts:
                counts[category_id] += 1
        if not counts:
            return None
        top_id = max(counts, key=lambda key: counts[key])
        if counts[top_id] <= 0:
            return None
        return names.get(top_id)

    @staticmethod
    def _recently_added_item(clothing_items: list[dict[str, Any]]) -> str | None:
        if not clothing_items:
            return None
        newest = DashboardModel.sort_recent_items(clothing_items)[0]
        name = str(newest.get("name") or "").strip()
        return name or None
