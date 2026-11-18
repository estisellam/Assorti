"""Append-only event store data access."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.events.exceptions import ConcurrencyConflictError
from app.models.event import Event


class EventRepository:
    """Repository for append-only domain event persistence."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_current_version(self, *, aggregate_type: str, aggregate_id: str) -> int:
        """Return the latest version for an aggregate, or 0 when no events exist."""
        statement = select(func.max(Event.version)).where(
            Event.aggregate_type == aggregate_type,
            Event.aggregate_id == aggregate_id,
        )
        value = self._session.scalar(statement)
        return int(value or 0)

    def append(
        self,
        *,
        aggregate_type: str,
        aggregate_id: str,
        event_type: str,
        version: int,
        user_id: UUID | None,
        payload: dict | None = None,
        metadata: dict | None = None,
    ) -> Event:
        """Persist a new immutable domain event at an explicit version."""
        event = Event(
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
            event_type=event_type,
            version=version,
            user_id=user_id,
            payload=dict(payload or {}),
            event_metadata=dict(metadata or {}),
        )
        try:
            with self._session.begin_nested():
                self._session.add(event)
                self._session.flush()
        except IntegrityError as exc:
            actual = self.get_current_version(
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_id,
            )
            raise ConcurrencyConflictError(
                expected_version=version - 1,
                actual_version=actual,
            ) from exc
        return event

    def append_many(
        self,
        *,
        aggregate_type: str,
        aggregate_id: str,
        expected_version: int,
        events: list[tuple[str, dict, dict]],
        user_id: UUID | None,
    ) -> list[Event]:
        """Append a batch of events with optimistic concurrency control.

        ``events`` is a list of ``(event_type, payload, metadata)`` tuples.
        """
        current = self.get_current_version(
            aggregate_type=aggregate_type,
            aggregate_id=aggregate_id,
        )
        if current != expected_version:
            raise ConcurrencyConflictError(
                expected_version=expected_version,
                actual_version=current,
            )

        persisted: list[Event] = []
        next_version = expected_version
        for event_type, payload, metadata in events:
            next_version += 1
            persisted.append(
                self.append(
                    aggregate_type=aggregate_type,
                    aggregate_id=aggregate_id,
                    event_type=event_type,
                    version=next_version,
                    user_id=user_id,
                    payload=payload,
                    metadata=metadata,
                )
            )
        return persisted

    def list_for_aggregate(
        self,
        *,
        aggregate_type: str,
        aggregate_id: str,
        limit: int | None = None,
    ) -> list[Event]:
        """Return events for a single aggregate in version order."""
        statement = (
            self._aggregate_statement(aggregate_type, aggregate_id)
            .order_by(Event.version.asc(), Event.created_at.asc(), Event.id.asc())
        )
        if limit is not None:
            statement = statement.limit(limit)
        return list(self._session.scalars(statement).all())

    def list_by_aggregate_type(
        self,
        *,
        aggregate_type: str,
        limit: int | None = None,
    ) -> list[Event]:
        """Return all events for an aggregate type in stream order."""
        statement = (
            select(Event)
            .where(Event.aggregate_type == aggregate_type)
            .order_by(
                Event.aggregate_id.asc(),
                Event.version.asc(),
                Event.created_at.asc(),
                Event.id.asc(),
            )
        )
        if limit is not None:
            statement = statement.limit(limit)
        return list(self._session.scalars(statement).all())

    def list_all(self, *, limit: int | None = None) -> list[Event]:
        """Return the full event stream in chronological order."""
        statement = select(Event).order_by(
            Event.created_at.asc(),
            Event.version.asc(),
            Event.id.asc(),
        )
        if limit is not None:
            statement = statement.limit(limit)
        return list(self._session.scalars(statement).all())

    def list_for_user(self, user_id: UUID, *, limit: int = 100) -> list[Event]:
        """Return recent events for a user, newest first."""
        statement = (
            select(Event)
            .where(Event.user_id == user_id)
            .order_by(Event.created_at.desc(), Event.version.desc(), Event.id.desc())
            .limit(limit)
        )
        return list(self._session.scalars(statement).all())

    def list_aggregate_ids(self, *, aggregate_type: str) -> list[str]:
        """Return distinct aggregate IDs for a type."""
        statement = (
            select(Event.aggregate_id)
            .where(Event.aggregate_type == aggregate_type)
            .distinct()
            .order_by(Event.aggregate_id.asc())
        )
        return [str(value) for value in self._session.scalars(statement).all()]

    @staticmethod
    def _aggregate_statement(aggregate_type: str, aggregate_id: str) -> Select[tuple[Event]]:
        return select(Event).where(
            Event.aggregate_type == aggregate_type,
            Event.aggregate_id == aggregate_id,
        )
