"""Read-model projections for event-sourced clothing and outfit aggregates."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.events.clothing_aggregate import ClothingItemAggregate
from app.events.outfit_aggregate import OutfitAggregate
from app.events.types import EventType
from app.models.clothing_item import ClothingItem
from app.models.event import Event
from app.models.outfit import Outfit
from app.models.outfit_item import OutfitItem


class ClothingItemProjection:
    """Project ClothingItem events onto the clothing_items read model."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def remove_item(self, item_id: UUID) -> None:
        """Drop the clothing read model and outfit join rows. Events stay in the store."""
        item = self._session.get(ClothingItem, item_id)
        if item is None:
            return
        self._session.execute(delete(OutfitItem).where(OutfitItem.clothing_item_id == item_id))
        self._session.delete(item)
        self._session.flush()

    def apply(self, event: Event) -> None:
        """Apply one stored event to the clothing read model."""
        payload = dict(event.payload or {})
        item_id = UUID(str(payload.get("id") or event.aggregate_id))

        if event.event_type == EventType.CLOTHING_CREATED:
            self._upsert(item_id, payload, create=True)
            return
        if event.event_type == EventType.CLOTHING_UPDATED:
            self._upsert(item_id, payload, create=False)
            return
        if event.event_type == EventType.CLOTHING_FAVORITED:
            item = self._session.get(ClothingItem, item_id)
            if item is not None:
                item.is_favorite = True
                self._session.flush()
            return
        if event.event_type == EventType.CLOTHING_DELETED:
            self.remove_item(item_id)
            return

    def rebuild_from_aggregate(self, aggregate: ClothingItemAggregate) -> None:
        """Replace the read-model row from a fully replayed aggregate."""
        state = aggregate.to_projection_dict()
        item_id = aggregate.aggregate_id
        existing = self._session.get(ClothingItem, item_id)
        if aggregate.deleted:
            if existing is not None:
                self._session.execute(
                    delete(OutfitItem).where(OutfitItem.clothing_item_id == item_id)
                )
                self._session.delete(existing)
                self._session.flush()
            return
        if existing is None:
            self._session.add(
                ClothingItem(
                    id=item_id,
                    user_id=state["user_id"],
                    category_id=state["category_id"],
                    name=state["name"],
                    color=state["color"],
                    brand=state["brand"],
                    size=state["size"],
                    season=state["season"],
                    occasion=state["occasion"],
                    image_path=state["image_path"],
                    image_crop=state["image_crop"],
                    notes=state["notes"],
                    is_favorite=state["is_favorite"],
                    fashion_metadata=state["fashion_metadata"],
                    analysis_status=state["analysis_status"],
                )
            )
        else:
            for field in (
                "user_id",
                "category_id",
                "name",
                "color",
                "brand",
                "size",
                "season",
                "occasion",
                "image_path",
                "image_crop",
                "notes",
                "is_favorite",
                "fashion_metadata",
                "analysis_status",
            ):
                setattr(existing, field, state[field])
        self._session.flush()

    def _upsert(self, item_id: UUID, payload: dict, *, create: bool) -> None:
        item = self._session.get(ClothingItem, item_id)
        if item is None:
            if not create and "user_id" not in payload:
                return
            item = ClothingItem(
                id=item_id,
                user_id=UUID(str(payload["user_id"])),
                category_id=UUID(str(payload["category_id"])),
                name=str(payload.get("name") or ""),
            )
            self._session.add(item)

        if "category_id" in payload and payload["category_id"] is not None:
            item.category_id = UUID(str(payload["category_id"]))
        for field in (
            "name",
            "color",
            "brand",
            "size",
            "season",
            "occasion",
            "image_path",
            "image_crop",
            "notes",
            "analysis_status",
        ):
            if field in payload:
                setattr(item, field, payload[field])
        if "is_favorite" in payload:
            item.is_favorite = bool(payload["is_favorite"])
        if "fashion_metadata" in payload:
            item.fashion_metadata = payload["fashion_metadata"]
        self._session.flush()


class OutfitProjection:
    """Project Outfit events onto the outfits / outfit_items read models."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def apply(self, event: Event) -> None:
        payload = dict(event.payload or {})
        outfit_id = UUID(str(payload.get("id") or event.aggregate_id))

        if event.event_type in {
            EventType.OUTFIT_CREATED,
            EventType.OUTFIT_SAVED,
            EventType.OUTFIT_GENERATED,
        }:
            self._upsert_outfit(outfit_id, payload, create=True)
            return
        if event.event_type == EventType.OUTFIT_UPDATED:
            self._upsert_outfit(outfit_id, payload, create=False)
            return
        if event.event_type == EventType.OUTFIT_ITEM_ADDED:
            clothing_item_id = UUID(str(payload["clothing_item_id"]))
            existing = self._session.scalar(
                select(OutfitItem).where(
                    OutfitItem.outfit_id == outfit_id,
                    OutfitItem.clothing_item_id == clothing_item_id,
                )
            )
            if existing is None:
                self._session.add(
                    OutfitItem(outfit_id=outfit_id, clothing_item_id=clothing_item_id)
                )
                self._session.flush()
            return
        if event.event_type == EventType.OUTFIT_ITEM_REMOVED:
            clothing_item_id = UUID(str(payload["clothing_item_id"]))
            self._session.execute(
                delete(OutfitItem).where(
                    OutfitItem.outfit_id == outfit_id,
                    OutfitItem.clothing_item_id == clothing_item_id,
                )
            )
            self._session.flush()
            return
        if event.event_type == EventType.OUTFIT_DELETED:
            outfit = self._session.get(Outfit, outfit_id)
            if outfit is not None:
                self._session.delete(outfit)
                self._session.flush()

    def rebuild_from_aggregate(self, aggregate: OutfitAggregate) -> None:
        """Replace outfit + item links from a fully replayed aggregate."""
        state = aggregate.to_projection_dict()
        outfit_id = aggregate.aggregate_id
        existing = self._session.get(Outfit, outfit_id)
        if aggregate.deleted:
            if existing is not None:
                self._session.delete(existing)
                self._session.flush()
            return

        if existing is None:
            existing = Outfit(
                id=outfit_id,
                user_id=state["user_id"],
                name=state["name"],
            )
            self._session.add(existing)

        for field in (
            "user_id",
            "name",
            "description",
            "season",
            "occasion",
            "is_favorite",
            "image_path",
            "generated_by",
            "source_conversation_id",
            "style_label",
            "color_strategy",
        ):
            setattr(existing, field, state[field])
        self._session.flush()

        self._session.execute(delete(OutfitItem).where(OutfitItem.outfit_id == outfit_id))
        for index, clothing_item_id in enumerate(state["clothing_item_ids"]):
            self._session.add(
                OutfitItem(
                    outfit_id=outfit_id,
                    clothing_item_id=clothing_item_id,
                    sort_order=index,
                )
            )
        self._session.flush()

    def _upsert_outfit(self, outfit_id: UUID, payload: dict, *, create: bool) -> None:
        outfit = self._session.get(Outfit, outfit_id)
        if outfit is None:
            if not create and "user_id" not in payload:
                return
            outfit = Outfit(
                id=outfit_id,
                user_id=UUID(str(payload["user_id"])),
                name=str(payload.get("name") or ""),
            )
            self._session.add(outfit)

        for field in (
            "name",
            "description",
            "season",
            "occasion",
            "image_path",
            "generated_by",
            "style_label",
            "color_strategy",
        ):
            if field in payload:
                setattr(outfit, field, payload[field])
        if "is_favorite" in payload:
            outfit.is_favorite = bool(payload["is_favorite"])
        if "source_conversation_id" in payload:
            raw = payload["source_conversation_id"]
            outfit.source_conversation_id = UUID(str(raw)) if raw else None
        self._session.flush()
