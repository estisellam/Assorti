"""Rebuild read-model projections by replaying the event store."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.events.clothing_aggregate import ClothingItemAggregate
from app.events.outfit_aggregate import OutfitAggregate
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.events.types import AggregateType
from app.models.clothing_item import ClothingItem
from app.models.outfit import Outfit
from app.models.outfit_item import OutfitItem
from app.repositories.event_repository import EventRepository
from app.services.event_store_service import EventStoreService

logger = logging.getLogger(__name__)


class ProjectionReplayService:
    """Replay event streams to rebuild clothing and outfit read models."""

    def __init__(
        self,
        session: Session,
        event_store: EventStoreService,
        event_repository: EventRepository,
        clothing_projection: ClothingItemProjection,
        outfit_projection: OutfitProjection,
    ) -> None:
        self._session = session
        self._event_store = event_store
        self._event_repository = event_repository
        self._clothing_projection = clothing_projection
        self._outfit_projection = outfit_projection

    def replay_all(self, *, clear_read_models: bool = True) -> dict[str, int]:
        """Rebuild clothing and outfit projections from the event store."""
        clothing_count = self.replay_aggregate_type(
            AggregateType.CLOTHING_ITEM,
            clear_read_models=clear_read_models,
        )
        outfit_count = self.replay_aggregate_type(
            AggregateType.OUTFIT,
            clear_read_models=clear_read_models,
        )
        self._session.commit()
        return {
            "clothing_items": clothing_count,
            "outfits": outfit_count,
        }

    def replay_aggregate_type(
        self,
        aggregate_type: str,
        *,
        clear_read_models: bool = True,
    ) -> int:
        """Replay every aggregate of one type into its projection."""
        if clear_read_models:
            self._clear_read_models(aggregate_type)

        aggregate_ids = self._event_repository.list_aggregate_ids(
            aggregate_type=aggregate_type
        )
        rebuilt = 0
        for raw_id in aggregate_ids:
            aggregate_id = UUID(raw_id)
            if aggregate_type == AggregateType.CLOTHING_ITEM:
                aggregate = self._event_store.load_clothing_aggregate(aggregate_id)
                self._clothing_projection.rebuild_from_aggregate(aggregate)
            elif aggregate_type == AggregateType.OUTFIT:
                aggregate = self._event_store.load_outfit_aggregate(aggregate_id)
                self._outfit_projection.rebuild_from_aggregate(aggregate)
            else:
                continue
            rebuilt += 1
        logger.info(
            "projection_replay_completed aggregate_type=%s count=%d",
            aggregate_type,
            rebuilt,
        )
        return rebuilt

    def replay_aggregate(self, *, aggregate_type: str, aggregate_id: UUID) -> None:
        """Rebuild a single aggregate projection from its event stream."""
        if aggregate_type == AggregateType.CLOTHING_ITEM:
            aggregate = self._event_store.load_clothing_aggregate(aggregate_id)
            self._clothing_projection.rebuild_from_aggregate(aggregate)
        elif aggregate_type == AggregateType.OUTFIT:
            aggregate = self._event_store.load_outfit_aggregate(aggregate_id)
            self._outfit_projection.rebuild_from_aggregate(aggregate)
        else:
            raise ValueError(f"Unsupported aggregate type: {aggregate_type}")
        self._session.commit()

    def _clear_read_models(self, aggregate_type: str) -> None:
        if aggregate_type == AggregateType.CLOTHING_ITEM:
            # Keep rows that have no event stream only when not clearing; full
            # rebuild removes projected rows so event store is source of truth.
            self._session.execute(delete(ClothingItem))
        elif aggregate_type == AggregateType.OUTFIT:
            self._session.execute(delete(OutfitItem))
            self._session.execute(delete(Outfit))
        self._session.flush()
