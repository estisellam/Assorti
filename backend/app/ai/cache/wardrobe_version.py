"""Wardrobe change detection for cache invalidation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from app.repositories.clothing_item_repository import ClothingItemRepository
    from app.repositories.outfit_repository import OutfitRepository


@dataclass(frozen=True)
class WardrobeVersionSignature:
    """Stable signature describing the current wardrobe snapshot."""

    token: str
    item_count: int
    outfit_count: int


class WardrobeVersionService:
    """Compute wardrobe version tokens used to invalidate caches."""

    def __init__(
        self,
        *,
        clothing_item_repository: ClothingItemRepository,
        outfit_repository: OutfitRepository,
    ) -> None:
        self._clothing_item_repository = clothing_item_repository
        self._outfit_repository = outfit_repository

    def compute_signature(self, user_id: UUID) -> WardrobeVersionSignature:
        """Return a stable signature for the user's current wardrobe."""
        item_count, item_revision = self._clothing_item_repository.get_version_stats(user_id)
        outfit_count, outfit_revision = self._outfit_repository.get_version_stats(user_id)
        raw = f"{item_count}:{item_revision}:{outfit_count}:{outfit_revision}"
        token = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
        return WardrobeVersionSignature(
            token=token,
            item_count=item_count,
            outfit_count=outfit_count,
        )
