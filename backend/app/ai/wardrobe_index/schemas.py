"""Schemas for the outfit engine wardrobe index."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.ai.schemas.wardrobe_context import WardrobeItemContext


@dataclass(frozen=True)
class IndexedGarment:
    """One owned garment normalized for outfit engine search."""

    item: WardrobeItemContext
    bucket: str


@dataclass(frozen=True)
class WardrobeIndex:
    """Complete, bucketed wardrobe snapshot for deterministic outfit generation."""

    user_id: UUID
    version_token: str
    garments: tuple[IndexedGarment, ...]
    total_items: int

    def all_items(self) -> list[WardrobeItemContext]:
        """Return every combinable garment in stable index order."""
        return [entry.item for entry in self.garments]

    def items_by_id(self) -> dict[UUID, WardrobeItemContext]:
        """Return a lookup map for garment metadata."""
        return {entry.item.id: entry.item for entry in self.garments}

    def by_bucket(self) -> dict[str, list[WardrobeItemContext]]:
        """Return garments grouped by engine bucket."""
        buckets: dict[str, list[WardrobeItemContext]] = {}
        for entry in self.garments:
            buckets.setdefault(entry.bucket, []).append(entry.item)
        return buckets

    def bucket_counts(self) -> dict[str, int]:
        """Return garment counts per engine bucket."""
        counts: dict[str, int] = {}
        for entry in self.garments:
            counts[entry.bucket] = counts.get(entry.bucket, 0) + 1
        return counts
