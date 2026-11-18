"""Load and cache complete wardrobe indexes for the outfit engine."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.ai.cache.account_erasure import erase_account_snapshots, require_snapshot_access
from app.core.exceptions import InvalidTokenError
from app.repositories.user_repository import UserRepository
from app.ai.cache.wardrobe_version import WardrobeVersionService
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.wardrobe_index.cache import WardrobeIndexCache, WardrobeIndexCacheKey
from app.ai.wardrobe_index.mapper import map_clothing_items
from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex
from app.repositories.clothing_item_repository import ClothingItemRepository


class OutfitWardrobeProvider(Protocol):
    """Provides the complete wardrobe index for outfit generation."""

    def get_index(self, user_id: UUID) -> WardrobeIndex:
        """Return the cached or freshly built wardrobe index for a user."""


class CachedOutfitWardrobeProvider:
    """Build and cache a complete wardrobe index invalidated by wardrobe version."""

    def __init__(
        self,
        *,
        clothing_item_repository: ClothingItemRepository,
        wardrobe_version_service: WardrobeVersionService,
        wardrobe_index_cache: WardrobeIndexCache | None = None,
    ) -> None:
        self._clothing_item_repository = clothing_item_repository
        self._wardrobe_version_service = wardrobe_version_service
        self._cache = wardrobe_index_cache or WardrobeIndexCache()

    def get_index(self, user_id: UUID) -> WardrobeIndex:
        """Return the user's complete wardrobe index."""
        self._require_owner(user_id)
        index = self._get_index(user_id)
        self._require_owner(user_id)
        return index

    def _require_owner(self, user_id: UUID) -> None:
        require_snapshot_access(user_id)
        if not UserRepository(self._clothing_item_repository._session).exists_by_id(user_id):
            erase_account_snapshots(user_id)
            raise InvalidTokenError()

    def _get_index(self, user_id: UUID) -> WardrobeIndex:
        signature = self._wardrobe_version_service.compute_signature(user_id)
        cache_key = WardrobeIndexCacheKey(
            user_id=user_id,
            wardrobe_version=signature.token,
        )
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached

        clothing_items = [
            item
            for item in self._clothing_item_repository.list_all_by_user(user_id)
            if item.analysis_status == "confirmed"
        ]
        context_items = map_clothing_items(clothing_items)
        garments = tuple(
            IndexedGarment(
                item=item,
                bucket=engine_bucket(item.category, item.name),
            )
            for item in context_items
        )
        index = WardrobeIndex(
            user_id=user_id,
            version_token=signature.token,
            garments=garments,
            total_items=signature.item_count,
        )
        self._cache.set(cache_key, index)
        return index
