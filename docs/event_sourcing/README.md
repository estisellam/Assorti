# Event Sourcing Documentation Index

Event store, aggregates, projections, and replay for Assorté.

## Root Documents

| Document | Description |
|----------|-------------|
| [`EVENT_SOURCING.md`](../../EVENT_SOURCING.md) | Full Event Sourcing design (store, commands, replay, projections) |

## Key Paths

| Path | Purpose |
|------|---------|
| `backend/app/models/event.py` | Versioned event ORM model |
| `backend/app/events/types.py` | Aggregate + event type constants |
| `backend/app/events/clothing_aggregate.py` | ClothingItem aggregate |
| `backend/app/events/outfit_aggregate.py` | Outfit aggregate |
| `backend/app/events/projections.py` | Read-model projectors |
| `backend/app/events/replay.py` | Projection rebuild from streams |
| `backend/app/services/event_store_service.py` | Load/save aggregates + append |
| `backend/app/repositories/event_repository.py` | Append-only persistence |
| `backend/alembic/versions/0009_event_store.py` | Initial events table |
| `backend/alembic/versions/0010_event_store_versioning.py` | Version + metadata |

## Tests

- `tests/events/test_event_sourcing.py` — append, replay, conflicts, projections
- `tests/services/test_event_store_service.py` — store helpers / auth-style append

## Source of truth

For **ClothingItem** and **Outfit**, the Event Store is the source of truth. SQL tables are projections used by the existing API and UI.
