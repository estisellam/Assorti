"""ClothingItem event-sourced aggregate."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from app.events.aggregate import AggregateRoot, DomainEvent
from app.events.types import EventType


@dataclass
class ClothingItemAggregate(AggregateRoot):
    """Source-of-truth aggregate for a wardrobe clothing item."""

    user_id: UUID | None = None
    category_id: UUID | None = None
    name: str = ""
    color: str | None = None
    brand: str | None = None
    size: str | None = None
    season: str | None = None
    occasion: str | None = None
    image_path: str | None = None
    image_crop: dict[str, Any] | None = None
    notes: str | None = None
    is_favorite: bool = False
    fashion_metadata: dict[str, Any] | None = None
    analysis_status: str = "pending"
    deleted: bool = False
    _snapshot: dict[str, Any] = field(default_factory=dict, init=False, repr=False)

    @classmethod
    def create(cls, *, user_id: UUID, data: dict[str, Any]) -> ClothingItemAggregate:
        """Create a new clothing item aggregate and raise ClothingCreated."""
        aggregate_id = uuid4()
        aggregate = cls(aggregate_id=aggregate_id)
        payload = {
            "id": str(aggregate_id),
            "user_id": str(user_id),
            **_serialize_clothing_fields(data),
        }
        aggregate._raise(DomainEvent(event_type=EventType.CLOTHING_CREATED, payload=payload))
        return aggregate

    def update(self, updates: dict[str, Any]) -> None:
        """Apply field updates; raise ClothingUpdated and optionally ClothingFavorited."""
        if self.deleted:
            raise ValueError("Cannot update a deleted clothing item.")
        if not updates:
            return
        was_favorite = self.is_favorite
        payload = {
            "id": str(self.aggregate_id),
            "fields": sorted(updates.keys()),
            **_serialize_clothing_fields(updates),
        }
        self._raise(DomainEvent(event_type=EventType.CLOTHING_UPDATED, payload=payload))
        if updates.get("is_favorite") is True and not was_favorite:
            self._raise(
                DomainEvent(
                    event_type=EventType.CLOTHING_FAVORITED,
                    payload={"id": str(self.aggregate_id), "is_favorite": True},
                )
            )

    def favorite(self) -> None:
        """Mark the item as favorite."""
        self.update({"is_favorite": True})

    def delete(self) -> None:
        """Soft-delete via ClothingDeleted event."""
        if self.deleted:
            return
        self._raise(
            DomainEvent(
                event_type=EventType.CLOTHING_DELETED,
                payload={
                    "id": str(self.aggregate_id),
                    "user_id": str(self.user_id) if self.user_id else None,
                    "image_path": self.image_path,
                },
            )
        )

    def apply(self, event: DomainEvent) -> None:
        payload = event.payload
        if event.event_type == EventType.CLOTHING_CREATED:
            self.user_id = UUID(str(payload["user_id"]))
            self._apply_fields(payload)
            self.deleted = False
            return
        if event.event_type == EventType.CLOTHING_UPDATED:
            self._apply_fields(payload)
            return
        if event.event_type == EventType.CLOTHING_FAVORITED:
            self.is_favorite = True
            return
        if event.event_type == EventType.CLOTHING_DELETED:
            self.deleted = True
            return

    def _apply_fields(self, payload: dict[str, Any]) -> None:
        if "category_id" in payload and payload["category_id"] is not None:
            self.category_id = UUID(str(payload["category_id"]))
        for field_name in (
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
            if field_name in payload:
                setattr(self, field_name, payload[field_name])
        if "is_favorite" in payload:
            self.is_favorite = bool(payload["is_favorite"])
        if "fashion_metadata" in payload:
            self.fashion_metadata = payload["fashion_metadata"]

    def to_projection_dict(self) -> dict[str, Any]:
        """Return the current state for the clothing_items read model."""
        return {
            "id": self.aggregate_id,
            "user_id": self.user_id,
            "category_id": self.category_id,
            "name": self.name,
            "color": self.color,
            "brand": self.brand,
            "size": self.size,
            "season": self.season,
            "occasion": self.occasion,
            "image_path": self.image_path,
            "image_crop": self.image_crop,
            "notes": self.notes,
            "is_favorite": self.is_favorite,
            "fashion_metadata": self.fashion_metadata,
            "analysis_status": self.analysis_status,
            "deleted": self.deleted,
        }


def _serialize_clothing_fields(data: dict[str, Any]) -> dict[str, Any]:
    serialized: dict[str, Any] = {}
    for key, value in data.items():
        if key == "category_id" and value is not None:
            serialized[key] = str(value)
        elif key == "id" and value is not None:
            serialized[key] = str(value)
        else:
            serialized[key] = value
    return serialized
