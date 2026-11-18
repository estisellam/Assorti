"""Adèle stylist desktop model."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

from core.api_client import AI_REQUEST_TIMEOUT, ApiClient, ApiClientError
from core.auth_session import AuthSession
from modules.stylist.presentation import is_developer_mode
from shared.base import BaseModel

logger = logging.getLogger(__name__)


class StylistModel(BaseModel):
    """Conversation and messaging API access for Adèle."""

    def __init__(self, api_client: ApiClient, session: AuthSession) -> None:
        self._api_client = api_client
        self._session = session
        self._media_cache: dict[str, bytes] = {}

    def list_conversations(self, *, page: int = 1, page_size: int = 50) -> dict[str, Any]:
        """Return paginated conversations for the authenticated user."""
        return self._api_client.get(
            "/conversations",
            params={"page": page, "page_size": page_size},
            access_token=self._access_token(),
        )

    def create_conversation(self, title: str | None = None) -> dict[str, Any]:
        """Start a new conversation thread."""
        logger.info("Model.create_conversation title=%r", title)
        payload = {"title": title} if title else {}
        return self._api_client.post(
            "/conversations",
            payload,
            access_token=self._access_token(),
        )

    def get_conversation(self, conversation_id: str) -> dict[str, Any]:
        """Return a conversation with messages."""
        return self._api_client.get(
            f"/conversations/{conversation_id}",
            access_token=self._access_token(),
        )

    def delete_conversation(self, conversation_id: str) -> None:
        """Delete a conversation owned by the authenticated user."""
        self._api_client.delete(
            f"/conversations/{conversation_id}",
            access_token=self._access_token(),
        )

    def update_conversation_title(self, conversation_id: str, title: str) -> dict[str, Any]:
        """Rename a conversation thread."""
        return self._api_client.patch(
            f"/conversations/{conversation_id}",
            {"title": title.strip()},
            access_token=self._access_token(),
        )

    def send_message(
        self,
        conversation_id: str,
        *,
        content: str,
        explicit_intent: str | None = None,
        requested_style: str | None = None,
        requested_occasion: str | None = None,
        requested_season: str | None = None,
        creativity_level: int | None = None,
    ) -> dict[str, Any]:
        """Send a message to Adèle within a conversation."""
        logger.info(
            "Model.send_message conversation_id=%s explicit_intent=%r",
            conversation_id,
            explicit_intent,
        )
        payload: dict[str, Any] = {"content": content.strip()}
        if explicit_intent:
            payload["explicit_intent"] = explicit_intent
        if requested_style:
            payload["requested_style"] = requested_style
        if requested_occasion:
            payload["requested_occasion"] = requested_occasion
        if requested_season:
            payload["requested_season"] = requested_season
        if creativity_level is not None:
            payload["creativity_level"] = creativity_level
        if is_developer_mode():
            payload["developer_mode"] = True
        return self._api_client.post(
            f"/conversations/{conversation_id}/messages",
            payload,
            access_token=self._access_token(),
            timeout=AI_REQUEST_TIMEOUT,
        )

    def stream_message(
        self,
        conversation_id: str,
        *,
        content: str,
        explicit_intent: str | None = None,
        requested_style: str | None = None,
        requested_occasion: str | None = None,
        requested_season: str | None = None,
        creativity_level: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Stream a message to Adèle as SSE events (`token`, `status`, `done`)."""

        logger.info(
            "Model.stream_message conversation_id=%s explicit_intent=%r",
            conversation_id,
            explicit_intent,
        )
        payload: dict[str, Any] = {"content": content.strip()}
        if explicit_intent:
            payload["explicit_intent"] = explicit_intent
        if requested_style:
            payload["requested_style"] = requested_style
        if requested_occasion:
            payload["requested_occasion"] = requested_occasion
        if requested_season:
            payload["requested_season"] = requested_season
        if creativity_level is not None:
            payload["creativity_level"] = creativity_level
        if is_developer_mode():
            payload["developer_mode"] = True
        return self._api_client.stream_sse(
            f"/conversations/{conversation_id}/chat/stream",
            payload,
            access_token=self._access_token(),
            timeout=AI_REQUEST_TIMEOUT,
        )

    def list_clothing_items(self) -> list[dict[str, Any]]:
        """Return wardrobe items for enriching recommendation cards."""
        response = self._api_client.get(
            "/clothing-items",
            access_token=self._access_token(),
        )
        return list(response.get("items", []))

    def list_outfits(self) -> list[dict[str, Any]]:
        """Return outfits for enriching outfit recommendation cards."""
        response = self._api_client.get(
            "/outfits",
            access_token=self._access_token(),
        )
        return list(response.get("items", []))

    def resolve_media_url(self, path: str | None) -> str | None:
        """Resolve a media path against the API origin."""
        return self._api_client.media_url(path)

    def preload_media(self, paths: list[str]) -> None:
        """Warm the media cache for known wardrobe and outfit images."""
        for path in paths:
            url = self.resolve_media_url(path)
            if url is None or url in self._media_cache:
                continue
            try:
                self._media_cache[url] = self._api_client.get_bytes(url)
            except ApiClientError:
                continue

    def load_media(self, url: str) -> bytes:
        """Load binary media content."""
        cached = self._media_cache.get(url)
        if cached is not None:
            return cached
        content = self._api_client.get_bytes(url)
        self._media_cache[url] = content
        return content

    def load_user_avatar(self) -> tuple[bytes | None, str]:
        """Return the signed-in user's avatar bytes and display initial."""
        user = self._session.current_user or {}
        display_name = str(user.get("display_name") or user.get("email") or "You").strip()
        initial = display_name[0].upper() if display_name else "Y"
        media_url = self.resolve_media_url(user.get("avatar_url"))
        if media_url is None:
            return None, initial
        try:
            return self.load_media(media_url), initial
        except ApiClientError:
            return None, initial

    def save_generated_outfit(
        self,
        *,
        name: str,
        clothing_item_ids: list[str],
        occasion: str | None = None,
        season: str | None = None,
        style_label: str | None = None,
        color_strategy: str | None = None,
        conversation_id: str | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        """Persist an Adèle-generated outfit referencing existing wardrobe items."""
        payload: dict[str, Any] = {
            "name": name.strip(),
            "description": description or "Curated by Adèle from your styling session.",
            "occasion": occasion,
            "season": season,
            "generated_by": "adele",
            "style_label": style_label,
            "color_strategy": color_strategy,
        }
        if conversation_id:
            payload["source_conversation_id"] = conversation_id
        outfit = self._api_client.post(
            "/outfits",
            payload,
            access_token=self._access_token(),
        )
        outfit_id = str(outfit["id"])
        for item_id in clothing_item_ids:
            self._api_client.post(
                f"/outfits/{outfit_id}/items",
                {"clothing_item_id": item_id},
                access_token=self._access_token(),
            )
        return self._api_client.get(
            f"/outfits/{outfit_id}",
            access_token=self._access_token(),
        )

    def find_outfit_signature(self, clothing_item_ids: list[str]) -> dict[str, Any] | None:
        """Return an existing outfit with the same clothing items, if any."""
        target = frozenset(str(item_id) for item_id in clothing_item_ids)
        if not target:
            return None
        outfits = self.list_outfits()
        for outfit in outfits:
            item_ids = frozenset(
                str(item.get("id"))
                for item in (outfit.get("clothing_items") or [])
                if item.get("id")
            )
            if item_ids == target:
                return outfit
        return None

    def _access_token(self) -> str:
        token = self._session.access_token
        if token is None:
            raise RuntimeError("You must be signed in to use Adèle.")
        return token
