"""Event store service: append-only source of truth with projections."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.events.aggregate import AggregateRoot, DomainEvent
from app.events.clothing_aggregate import ClothingItemAggregate
from app.events.exceptions import AggregateNotFoundError
from app.events.outfit_aggregate import OutfitAggregate
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.events.types import AggregateType
from app.models.event import Event
from app.repositories.event_repository import EventRepository

logger = logging.getLogger(__name__)


class EventStoreService:
    """Append-only event store with aggregate load/save and projection hooks."""

    def __init__(
        self,
        event_repository: EventRepository,
        clothing_projection: ClothingItemProjection | None = None,
        outfit_projection: OutfitProjection | None = None,
    ) -> None:
        self._event_repository = event_repository
        self._clothing_projection = clothing_projection
        self._outfit_projection = outfit_projection

    def append(
        self,
        *,
        aggregate_type: str,
        aggregate_id: UUID | str,
        event_type: str,
        user_id: UUID | None,
        payload: dict | None = None,
        metadata: dict | None = None,
        expected_version: int | None = None,
    ) -> Event | None:
        """Append a single event. Used by non-ES callers (e.g. auth audit).

        When ``expected_version`` is omitted, the next version is chosen
        automatically without a conflict check against a caller-held version.
        """
        aggregate_key = str(aggregate_id)
        try:
            current = self._event_repository.get_current_version(
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_key,
            )
            version = (expected_version + 1) if expected_version is not None else current + 1
            if expected_version is not None and current != expected_version:
                from app.events.exceptions import ConcurrencyConflictError

                raise ConcurrencyConflictError(
                    expected_version=expected_version,
                    actual_version=current,
                )
            event = self._event_repository.append(
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_key,
                event_type=event_type,
                version=version,
                user_id=user_id,
                payload=payload,
                metadata=metadata,
            )
            self._event_repository._session.commit()  # noqa: SLF001
            self._event_repository._session.refresh(event)  # noqa: SLF001
            return event
        except Exception:
            logger.exception(
                "event_store_append_failed aggregate_type=%s event_type=%s user_id=%s",
                aggregate_type,
                event_type,
                user_id,
            )
            return None

    def save_aggregate(
        self,
        aggregate: AggregateRoot,
        *,
        aggregate_type: str,
        user_id: UUID | None,
        metadata: dict[str, Any] | None = None,
    ) -> list[Event]:
        """Persist pending aggregate events and update the read-model projection."""
        pending = list(aggregate.pending_events)
        if not pending:
            return []

        expected_version = aggregate.version
        batch = [
            (
                event.event_type,
                dict(event.payload),
                {**(metadata or {}), **dict(event.metadata)},
            )
            for event in pending
        ]
        persisted = self._event_repository.append_many(
            aggregate_type=aggregate_type,
            aggregate_id=str(aggregate.aggregate_id),
            expected_version=expected_version,
            events=batch,
            user_id=user_id,
        )
        aggregate.version = expected_version + len(persisted)
        aggregate.clear_pending_events()

        self._project_events(aggregate_type, persisted)
        self._event_repository._session.commit()  # noqa: SLF001
        return persisted

    def load_clothing_aggregate(self, aggregate_id: UUID) -> ClothingItemAggregate:
        """Rebuild a clothing aggregate from its event stream."""
        events = self._load_domain_events(AggregateType.CLOTHING_ITEM, aggregate_id)
        if not events:
            raise AggregateNotFoundError(AggregateType.CLOTHING_ITEM)
        aggregate = ClothingItemAggregate(aggregate_id=aggregate_id)
        aggregate.load_from_history(events)
        return aggregate

    def load_outfit_aggregate(self, aggregate_id: UUID) -> OutfitAggregate:
        """Rebuild an outfit aggregate from its event stream."""
        events = self._load_domain_events(AggregateType.OUTFIT, aggregate_id)
        if not events:
            raise AggregateNotFoundError(AggregateType.OUTFIT)
        aggregate = OutfitAggregate(aggregate_id=aggregate_id)
        aggregate.load_from_history(events)
        return aggregate

    def list_for_aggregate(
        self,
        *,
        aggregate_type: str,
        aggregate_id: UUID | str,
        limit: int | None = None,
    ) -> list[Event]:
        """Return events for a single aggregate."""
        return self._event_repository.list_for_aggregate(
            aggregate_type=aggregate_type,
            aggregate_id=str(aggregate_id),
            limit=limit,
        )

    def list_for_user(self, user_id: UUID, *, limit: int = 100) -> list[Event]:
        """Return recent events for a user."""
        return self._event_repository.list_for_user(user_id, limit=limit)

    def get_current_version(self, *, aggregate_type: str, aggregate_id: UUID | str) -> int:
        """Return the current stream version for an aggregate."""
        return self._event_repository.get_current_version(
            aggregate_type=aggregate_type,
            aggregate_id=str(aggregate_id),
        )

    def _load_domain_events(
        self,
        aggregate_type: str,
        aggregate_id: UUID,
    ) -> list[DomainEvent]:
        stored = self._event_repository.list_for_aggregate(
            aggregate_type=aggregate_type,
            aggregate_id=str(aggregate_id),
        )
        return [
            DomainEvent(
                event_type=event.event_type,
                payload=dict(event.payload or {}),
                metadata=dict(event.event_metadata or {}),
            )
            for event in stored
        ]

    def _project_events(self, aggregate_type: str, events: list[Event]) -> None:
        if aggregate_type == AggregateType.CLOTHING_ITEM and self._clothing_projection:
            for event in events:
                self._clothing_projection.apply(event)
        elif aggregate_type == AggregateType.OUTFIT and self._outfit_projection:
            for event in events:
                self._outfit_projection.apply(event)
