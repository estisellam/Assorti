"""Resolve selected outfit item IDs into renderable payloads from WardrobeIndex."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.ai.schemas.wardrobe_context import WardrobeContext, WardrobeItemContext
from app.ai.wardrobe_index.schemas import WardrobeIndex


@dataclass(frozen=True)
class RenderableOutfitResolution:
    """Result of resolving locked outfit item IDs."""

    items: tuple[dict[str, str], ...]
    missing_item_ids: tuple[UUID, ...]

    @property
    def is_complete(self) -> bool:
        """Return True when every requested item ID was resolved."""
        return not self.missing_item_ids


class RenderableOutfitResolver:
    """Convert selected outfit item IDs into renderable clothing payloads."""

    @staticmethod
    def item_to_payload(item: WardrobeItemContext) -> dict[str, str]:
        """Build the renderable payload expected by caption and validation layers."""
        payload: dict[str, str] = {
            "id": str(item.id),
            "name": item.name,
            "category": item.category,
        }
        if item.color:
            payload["color"] = item.color
        if item.image_path:
            payload["image_path"] = item.image_path
        if item.fashion_metadata and item.fashion_metadata.material:
            payload["material"] = item.fashion_metadata.material
        return payload

    @staticmethod
    def build_lookup_from_context(wardrobe_context: WardrobeContext) -> dict[UUID, WardrobeItemContext]:
        """Build a fallback lookup from scoped conversational context collections."""
        lookup: dict[UUID, WardrobeItemContext] = {}
        for collection_name in ("wardrobe_items", "favorite_items", "recently_added"):
            for item in getattr(wardrobe_context, collection_name):
                lookup.setdefault(item.id, item)
        return lookup

    def resolve(
        self,
        item_ids: tuple[UUID, ...],
        *,
        wardrobe_index: WardrobeIndex | None,
        fallback_context: WardrobeContext | None = None,
    ) -> RenderableOutfitResolution:
        """Resolve item IDs to renderable payloads, preserving selection order."""
        lookup = self._build_lookup(
            wardrobe_index=wardrobe_index,
            fallback_context=fallback_context,
        )
        rendered: list[dict[str, str]] = []
        missing: list[UUID] = []
        for item_id in item_ids:
            item = lookup.get(item_id)
            if item is None:
                missing.append(item_id)
                continue
            rendered.append(self.item_to_payload(item))
        return RenderableOutfitResolution(
            items=tuple(rendered),
            missing_item_ids=tuple(missing),
        )

    def resolve_items(
        self,
        item_ids: tuple[UUID, ...],
        *,
        wardrobe_index: WardrobeIndex | None,
        fallback_context: WardrobeContext | None = None,
    ) -> list[dict[str, str]]:
        """Return renderable payloads as a list for existing call sites."""
        return list(
            self.resolve(
                item_ids,
                wardrobe_index=wardrobe_index,
                fallback_context=fallback_context,
            ).items
        )

    @staticmethod
    def _build_lookup(
        *,
        wardrobe_index: WardrobeIndex | None,
        fallback_context: WardrobeContext | None,
    ) -> dict[UUID, WardrobeItemContext]:
        lookup: dict[UUID, WardrobeItemContext] = {}
        if fallback_context is not None:
            lookup.update(RenderableOutfitResolver.build_lookup_from_context(fallback_context))
        if wardrobe_index is not None:
            lookup.update(wardrobe_index.items_by_id())
        return lookup
