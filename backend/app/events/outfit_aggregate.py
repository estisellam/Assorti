"""Outfit event-sourced aggregate."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from app.events.aggregate import AggregateRoot, DomainEvent
from app.events.types import EventType


@dataclass
class OutfitAggregate(AggregateRoot):
    """Source-of-truth aggregate for a saved outfit."""

    user_id: UUID | None = None
    name: str = ""
    description: str | None = None
    season: str | None = None
    occasion: str | None = None
    is_favorite: bool = False
    image_path: str | None = None
    generated_by: str | None = None
    source_conversation_id: UUID | None = None
    style_label: str | None = None
    color_strategy: str | None = None
    clothing_item_ids: list[UUID] = field(default_factory=list)
    deleted: bool = False

    @classmethod
    def create(cls, *, user_id: UUID, data: dict[str, Any]) -> OutfitAggregate:
        """Create a new outfit aggregate and raise OutfitCreated."""
        aggregate_id = uuid4()
        aggregate = cls(aggregate_id=aggregate_id)
        payload = {
            "id": str(aggregate_id),
            "user_id": str(user_id),
            **_serialize_outfit_fields(data),
            "clothing_item_ids": [],
        }
        aggregate._raise(DomainEvent(event_type=EventType.OUTFIT_CREATED, payload=payload))
        return aggregate

    def update(self, updates: dict[str, Any]) -> None:
        if self.deleted:
            raise ValueError("Cannot update a deleted outfit.")
        if not updates:
            return
        payload = {
            "id": str(self.aggregate_id),
            "fields": sorted(updates.keys()),
            **_serialize_outfit_fields(updates),
        }
        self._raise(DomainEvent(event_type=EventType.OUTFIT_UPDATED, payload=payload))

    def add_item(self, clothing_item_id: UUID) -> None:
        if self.deleted:
            raise ValueError("Cannot modify a deleted outfit.")
        if clothing_item_id in self.clothing_item_ids:
            return
        self._raise(
            DomainEvent(
                event_type=EventType.OUTFIT_ITEM_ADDED,
                payload={
                    "id": str(self.aggregate_id),
                    "clothing_item_id": str(clothing_item_id),
                },
            )
        )

    def remove_item(self, clothing_item_id: UUID) -> None:
        if self.deleted:
            raise ValueError("Cannot modify a deleted outfit.")
        if clothing_item_id not in self.clothing_item_ids:
            return
        self._raise(
            DomainEvent(
                event_type=EventType.OUTFIT_ITEM_REMOVED,
                payload={
                    "id": str(self.aggregate_id),
                    "clothing_item_id": str(clothing_item_id),
                },
            )
        )

    def delete(self) -> None:
        if self.deleted:
            return
        self._raise(
            DomainEvent(
                event_type=EventType.OUTFIT_DELETED,
                payload={
                    "id": str(self.aggregate_id),
                    "user_id": str(self.user_id) if self.user_id else None,
                },
            )
        )

    def apply(self, event: DomainEvent) -> None:
        payload = event.payload
        event_type = event.event_type
        if event_type in {
            EventType.OUTFIT_CREATED,
            EventType.OUTFIT_SAVED,
            EventType.OUTFIT_GENERATED,
        }:
            self.user_id = UUID(str(payload["user_id"]))
            self._apply_fields(payload)
            raw_ids = payload.get("clothing_item_ids") or []
            self.clothing_item_ids = [UUID(str(item_id)) for item_id in raw_ids]
            self.deleted = False
            return
        if event_type == EventType.OUTFIT_UPDATED:
            self._apply_fields(payload)
            if "clothing_item_ids" in payload:
                self.clothing_item_ids = [
                    UUID(str(item_id)) for item_id in payload["clothing_item_ids"]
                ]
            return
        if event_type == EventType.OUTFIT_ITEM_ADDED:
            item_id = UUID(str(payload["clothing_item_id"]))
            if item_id not in self.clothing_item_ids:
                self.clothing_item_ids.append(item_id)
            return
        if event_type == EventType.OUTFIT_ITEM_REMOVED:
            item_id = UUID(str(payload["clothing_item_id"]))
            self.clothing_item_ids = [
                existing for existing in self.clothing_item_ids if existing != item_id
            ]
            return
        if event_type == EventType.OUTFIT_DELETED:
            self.deleted = True
            return

    def _apply_fields(self, payload: dict[str, Any]) -> None:
        for field_name in (
            "name",
            "description",
            "season",
            "occasion",
            "image_path",
            "generated_by",
            "style_label",
            "color_strategy",
        ):
            if field_name in payload:
                setattr(self, field_name, payload[field_name])
        if "is_favorite" in payload:
            self.is_favorite = bool(payload["is_favorite"])
        if "source_conversation_id" in payload:
            raw = payload["source_conversation_id"]
            self.source_conversation_id = UUID(str(raw)) if raw else None

    def to_projection_dict(self) -> dict[str, Any]:
        return {
            "id": self.aggregate_id,
            "user_id": self.user_id,
            "name": self.name,
            "description": self.description,
            "season": self.season,
            "occasion": self.occasion,
            "is_favorite": self.is_favorite,
            "image_path": self.image_path,
            "generated_by": self.generated_by,
            "source_conversation_id": self.source_conversation_id,
            "style_label": self.style_label,
            "color_strategy": self.color_strategy,
            "clothing_item_ids": list(self.clothing_item_ids),
            "deleted": self.deleted,
        }


def _serialize_outfit_fields(data: dict[str, Any]) -> dict[str, Any]:
    serialized: dict[str, Any] = {}
    for key, value in data.items():
        if key in {"source_conversation_id", "id", "user_id"} and value is not None:
            serialized[key] = str(value)
        elif key == "clothing_item_ids":
            serialized[key] = [str(item_id) for item_id in value]
        else:
            serialized[key] = value
    return serialized
