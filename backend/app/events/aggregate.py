"""Domain event value objects raised by aggregates."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """One immutable fact produced by an aggregate command."""

    event_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AggregateRoot:
    """Base class for event-sourced aggregates."""

    aggregate_id: UUID
    version: int = 0
    _pending_events: list[DomainEvent] = field(default_factory=list, init=False, repr=False)

    @property
    def pending_events(self) -> tuple[DomainEvent, ...]:
        return tuple(self._pending_events)

    def clear_pending_events(self) -> None:
        self._pending_events.clear()

    def _raise(self, event: DomainEvent) -> None:
        self.apply(event)
        self._pending_events.append(event)

    def apply(self, event: DomainEvent) -> None:
        """Apply an event to mutate aggregate state. Subclasses implement."""
        raise NotImplementedError

    def load_from_history(self, events: list[DomainEvent]) -> None:
        """Rebuild state by replaying the event stream."""
        for event in events:
            self.apply(event)
            self.version += 1
