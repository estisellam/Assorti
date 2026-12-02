"""Outfit business logic (event-sourced writes, projected reads)."""

from __future__ import annotations

from uuid import UUID

from app.core.exceptions import (
    ClothingItemNotFoundError,
    OutfitItemAlreadyExistsError,
    OutfitItemNotFoundError,
    OutfitNotFoundError,
)
from app.events.aggregate import DomainEvent
from app.events.exceptions import AggregateNotFoundError
from app.events.outfit_aggregate import OutfitAggregate
from app.events.types import AggregateType, EventType
from app.models.clothing_item import ClothingItem
from app.models.outfit import Outfit
from app.models.user import User
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.outfit_repository import OutfitFilters, OutfitRepository
from app.schemas.clothing_item import ClothingItemResponse
from app.schemas.outfit import (
    OutfitCreate,
    OutfitListResponse,
    OutfitResponse,
    OutfitSort,
    OutfitUpdate,
)
from app.services.event_store_service import EventStoreService


class OutfitService:
    """Service for outfit CRUD and item association operations."""

    def __init__(
        self,
        outfit_repository: OutfitRepository,
        clothing_item_repository: ClothingItemRepository,
        event_store: EventStoreService | None = None,
    ) -> None:
        self._outfit_repository = outfit_repository
        self._clothing_item_repository = clothing_item_repository
        self._event_store = event_store

    def list_outfits(
        self,
        user: User,
        filters: OutfitFilters,
        sort: OutfitSort,
    ) -> OutfitListResponse:
        """Return the authenticated user's outfits from the read model."""
        outfits = self._outfit_repository.list_by_user(user.id, filters, sort)
        total = self._outfit_repository.count_by_user(user.id, filters)
        return OutfitListResponse(
            items=[self._to_response(outfit) for outfit in outfits],
            total=total,
        )

    def get_outfit(self, user: User, outfit_id: UUID) -> OutfitResponse:
        """Return a single outfit owned by the user."""
        outfit = self._get_owned_outfit(user.id, outfit_id)
        return self._to_response(outfit)

    def create_outfit(self, user: User, payload: OutfitCreate) -> OutfitResponse:
        """Create an outfit by appending OutfitCreated and projecting."""
        self._require_event_store()
        aggregate = OutfitAggregate.create(
            user_id=user.id,
            data=self._payload_to_dict(payload),
        )
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.OUTFIT,
            user_id=user.id,
        )
        return self.get_outfit(user, aggregate.aggregate_id)

    def update_outfit(
        self,
        user: User,
        outfit_id: UUID,
        payload: OutfitUpdate,
    ) -> OutfitResponse:
        """Update an outfit via OutfitUpdated events."""
        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return self.get_outfit(user, outfit_id)

        if "name" in updates and updates["name"] is not None:
            updates["name"] = str(updates["name"]).strip()

        self._require_event_store()
        aggregate = self._load_or_bootstrap_aggregate(user.id, outfit_id)
        if aggregate.deleted or aggregate.user_id != user.id:
            raise OutfitNotFoundError()
        aggregate.update(updates)
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.OUTFIT,
            user_id=user.id,
        )
        return self.get_outfit(user, outfit_id)

    def delete_outfit(self, user: User, outfit_id: UUID) -> None:
        """Delete an outfit by appending OutfitDeleted."""
        self._require_event_store()
        aggregate = self._load_or_bootstrap_aggregate(user.id, outfit_id)
        if aggregate.deleted or aggregate.user_id != user.id:
            raise OutfitNotFoundError()
        aggregate.delete()
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.OUTFIT,
            user_id=user.id,
        )

    def list_outfit_items(self, user: User, outfit_id: UUID) -> OutfitResponse:
        """Return an outfit with all linked clothing items."""
        outfit = self._get_owned_outfit(user.id, outfit_id)
        return self._to_response(outfit)

    def add_outfit_item(
        self,
        user: User,
        outfit_id: UUID,
        clothing_item_id: UUID,
    ) -> OutfitResponse:
        """Add an existing clothing item owned by the user to an outfit."""
        self._ensure_owned_clothing_item(user.id, clothing_item_id)
        self._require_event_store()
        aggregate = self._load_or_bootstrap_aggregate(user.id, outfit_id)
        if aggregate.deleted or aggregate.user_id != user.id:
            raise OutfitNotFoundError()
        if clothing_item_id in aggregate.clothing_item_ids:
            raise OutfitItemAlreadyExistsError()
        aggregate.add_item(clothing_item_id)
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.OUTFIT,
            user_id=user.id,
        )
        return self.get_outfit(user, outfit_id)

    def remove_outfit_item(
        self,
        user: User,
        outfit_id: UUID,
        clothing_item_id: UUID,
    ) -> OutfitResponse:
        """Remove a clothing item from an outfit owned by the user."""
        self._ensure_owned_clothing_item(user.id, clothing_item_id)
        self._require_event_store()
        aggregate = self._load_or_bootstrap_aggregate(user.id, outfit_id)
        if aggregate.deleted or aggregate.user_id != user.id:
            raise OutfitNotFoundError()
        if clothing_item_id not in aggregate.clothing_item_ids:
            raise OutfitItemNotFoundError()
        aggregate.remove_item(clothing_item_id)
        self._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.OUTFIT,
            user_id=user.id,
        )
        return self.get_outfit(user, outfit_id)

    def _load_or_bootstrap_aggregate(
        self,
        user_id: UUID,
        outfit_id: UUID,
    ) -> OutfitAggregate:
        assert self._event_store is not None
        try:
            return self._event_store.load_outfit_aggregate(outfit_id)
        except AggregateNotFoundError:
            outfit = self._get_owned_outfit(user_id, outfit_id)
            clothing_item_ids = [
                link.clothing_item_id for link in outfit.outfit_items
            ]
            aggregate = OutfitAggregate(aggregate_id=outfit.id)
            aggregate._raise(  # noqa: SLF001 — bootstrap legacy row into the event stream
                DomainEvent(
                    event_type=EventType.OUTFIT_CREATED,
                    payload={
                        "id": str(outfit.id),
                        "user_id": str(outfit.user_id),
                        "name": outfit.name,
                        "description": outfit.description,
                        "season": outfit.season,
                        "occasion": outfit.occasion,
                        "is_favorite": outfit.is_favorite,
                        "image_path": outfit.image_path,
                        "generated_by": outfit.generated_by,
                        "source_conversation_id": (
                            str(outfit.source_conversation_id)
                            if outfit.source_conversation_id is not None
                            else None
                        ),
                        "style_label": outfit.style_label,
                        "color_strategy": outfit.color_strategy,
                        "clothing_item_ids": [str(item_id) for item_id in clothing_item_ids],
                    },
                    metadata={"bootstrap": True},
                )
            )
            self._event_store.save_aggregate(
                aggregate,
                aggregate_type=AggregateType.OUTFIT,
                user_id=user_id,
                metadata={"bootstrap": True},
            )
            return self._event_store.load_outfit_aggregate(outfit_id)

    def _get_owned_outfit(self, user_id: UUID, outfit_id: UUID) -> Outfit:
        outfit = self._outfit_repository.get_by_id_and_user(outfit_id, user_id)
        if outfit is None:
            raise OutfitNotFoundError()
        return outfit

    def _ensure_owned_clothing_item(
        self,
        user_id: UUID,
        clothing_item_id: UUID,
    ) -> ClothingItem:
        item = self._clothing_item_repository.get_by_id_and_user(
            clothing_item_id,
            user_id,
        )
        if item is None:
            raise ClothingItemNotFoundError()
        return item

    def _require_event_store(self) -> None:
        if self._event_store is None:
            raise RuntimeError("Event store is required for outfit write operations.")

    @staticmethod
    def _payload_to_dict(payload: OutfitCreate) -> dict[str, object]:
        return {
            "name": payload.name.strip(),
            "description": payload.description,
            "season": payload.season,
            "occasion": payload.occasion,
            "is_favorite": payload.is_favorite,
            "image_path": payload.image_path,
            "generated_by": payload.generated_by,
            "source_conversation_id": payload.source_conversation_id,
            "style_label": payload.style_label,
            "color_strategy": payload.color_strategy,
        }

    def find_exact_match(
        self,
        user: User,
        clothing_item_ids: list[UUID],
    ) -> OutfitResponse | None:
        """Return an existing outfit with the same clothing item set, if any."""
        target = frozenset(clothing_item_ids)
        if not target:
            return None
        outfits = self._outfit_repository.list_by_user(
            user.id,
            OutfitFilters(),
            OutfitSort.NEWEST,
        )
        for outfit in outfits:
            existing = frozenset(
                link.clothing_item_id for link in outfit.outfit_items
            )
            if existing == target:
                return self._to_response(outfit)
        return None

    @classmethod
    def _to_response(cls, outfit: Outfit) -> OutfitResponse:
        return OutfitResponse(
            id=outfit.id,
            name=outfit.name,
            description=outfit.description,
            season=outfit.season,
            occasion=outfit.occasion,
            is_favorite=outfit.is_favorite,
            image_path=outfit.image_path,
            generated_by=outfit.generated_by,
            source_conversation_id=outfit.source_conversation_id,
            style_label=outfit.style_label,
            color_strategy=outfit.color_strategy,
            created_at=outfit.created_at,
            updated_at=outfit.updated_at,
            clothing_items=[
                cls._clothing_item_to_response(link.clothing_item)
                for link in outfit.outfit_items
                if link.clothing_item is not None
            ],
        )

    @staticmethod
    def _clothing_item_to_response(item: ClothingItem) -> ClothingItemResponse:
        return ClothingItemResponse(
            id=item.id,
            name=item.name,
            category_id=item.category_id,
            category_name=item.category.name if item.category is not None else "",
            color=item.color,
            brand=item.brand,
            size=item.size,
            season=item.season,
            occasion=item.occasion,
            image_path=item.image_path,
            image_crop=item.image_crop,
            notes=item.notes,
            is_favorite=item.is_favorite,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )
