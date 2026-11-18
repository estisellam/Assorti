# Event Sourcing

Assorté uses **Event Sourcing** for Clothing Item and Outfit aggregates. The append-only **Event Store** is the source of truth. Relational tables `clothing_items`, `outfits`, and `outfit_items` are **read-model projections** rebuilt from events.

Authentication and conversations still emit audit events into the same store but are not fully event-sourced aggregates.

---

## Architecture

```text
┌─────────────┐     ┌──────────────────┐     ┌────────────────────┐
│   Command    │────▶│    Aggregate      │────▶│    Event Store      │
│ (service /   │     │ ClothingItem /    │     │ append-only events │
│  CQRS write) │     │ Outfit            │     │ versioned stream   │
└─────────────┘     └──────────────────┘     └─────────┬──────────┘
                                                       │
                                                       ▼
                                              ┌────────────────────┐
                                              │    Projections      │
                                              │ clothing_items      │
                                              │ outfits / items     │
                                              └─────────┬──────────┘
                                                       │
                                                       ▼
                                              ┌────────────────────┐
                                              │  Queries / API / UI │
                                              └────────────────────┘
```

### Replay

```text
Event Store ──replay──▶ Aggregate.load_from_history()
                              │
                              ▼
                     Projection.rebuild_from_aggregate()
                              │
                              ▼
                     Read models restored
```

---

## Event Store record

| Field | Description |
|-------|-------------|
| `id` | Event ID (UUID) |
| `aggregate_type` | e.g. `ClothingItem`, `Outfit` |
| `aggregate_id` | Aggregate identity |
| `event_type` | e.g. `ClothingCreated` |
| `version` | Sequential version per aggregate (unique) |
| `payload` | Event data |
| `metadata` | Correlation / bootstrap flags |
| `user_id` | Acting user (optional) |
| `created_at` | Timestamp |

Events are **never updated or deleted**. Concurrent writers with a stale `expected_version` receive `ConcurrencyConflictError` (HTTP 409).

---

## Supported aggregates and events

### ClothingItem

| Event | Effect |
|-------|--------|
| `ClothingCreated` | Create aggregate + project row |
| `ClothingUpdated` | Patch fields |
| `ClothingFavorited` | Set favorite |
| `ClothingDeleted` | Mark deleted; remove projection row |

### Outfit

| Event | Effect |
|-------|--------|
| `OutfitCreated` | Create aggregate + project row |
| `OutfitUpdated` | Patch fields |
| `OutfitItemAdded` / `OutfitItemRemoved` | Maintain item links |
| `OutfitDeleted` | Mark deleted; remove projection |

Legacy aliases `OutfitSaved` / `OutfitGenerated` remain readable during replay.

---

## Components

| Component | Path |
|-----------|------|
| Event model | `backend/app/models/event.py` |
| Event repository | `backend/app/repositories/event_repository.py` |
| Event store service | `backend/app/services/event_store_service.py` |
| Aggregates | `backend/app/events/clothing_aggregate.py`, `outfit_aggregate.py` |
| Projections | `backend/app/events/projections.py` |
| Replay | `backend/app/events/replay.py` |
| Migrations | `0009_event_store.py`, `0010_event_store_versioning.py` |

---

## Command flow

1. Service validates input (ownership, category, etc.).
2. Aggregate is created or loaded by **replaying** its event stream.
3. Aggregate raises domain events (pending).
4. `EventStoreService.save_aggregate` appends events with optimistic concurrency.
5. Projections update read models in the same unit of work.
6. API returns data from the projected tables (unchanged response schemas).

Legacy rows without a stream are **bootstrapped** on first write by emitting a create event from the current row, then continuing.

---

## Replay API (service)

```python
replay = ProjectionReplayService(...)
replay.replay_all(clear_read_models=True)
# or
replay.replay_aggregate(aggregate_type="ClothingItem", aggregate_id=item_id)
```

Wired in DI as `get_projection_replay_service`.

---

## Compatibility

Unchanged for callers:

- FastAPI routes and response schemas
- CQRS command/query dataclasses and dispatchers
- Desktop UI
- Adèle / RAG / AI pipeline
- Auth flows (still append user audit events)

---

## Tests

See `tests/events/test_event_sourcing.py`:

- Event append + versions
- Aggregate replay
- Version conflicts
- Projection rebuild / replay correctness
- Delete keeps events, clears projection
