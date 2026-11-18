# Part B — Data & Architectural Patterns (Chapters 11–19)

Inspected: `backend/app/database/database.py`, `dialects.py`, `models/*`, `repositories/*`, `services/*`, `events/*`, `services/event_store_service.py`, `cqrs/*`, Alembic versions list, clothing FK comments for SQL Server.

---

# Chapter 11 — SQLAlchemy

## Technology pause: SQLAlchemy ORM
| | |
|--|--|
| Problem | Map Python objects ↔ relational tables portably |
| How | Declarative models (`Mapped[]`), `Session`, `Engine`, Unit of Work on flush/commit |
| Why Assorté | Shared models for PostgreSQL (primary) and SQLite tests |
| Alternatives | Raw SQL, Tortoise, Django ORM |
| Why not | Already Python/FastAPI stack; need Alembic synergy |

## Engine factory (`database.py`)
- `resolve_database_url` — absolute path for SQLite files under project root; Postgres URLs pass through.
- `create_app_engine` — `pool_pre_ping=True`; PostgreSQL uses standard `QueuePool` (`pool_size` / `max_overflow` / `pool_recycle` / `pool_timeout`); SQL Server adds `fast_executemany`.
- `get_db` — yields `Session`, closes after request.
- `Base = DeclarativeBase` — all models inherit.

**What breaks if sessions never close:** Connection pool exhaustion.

---

# Chapter 12 — Database Models

## Tables / classes (all under `backend/app/models/`)

| Model | Table | Purpose |
|-------|-------|---------|
| `User` | `users` | Auth identity, profile, avatar_url, style_preferences JSON |
| `Category` | `categories` | Wardrobe taxonomy |
| `ClothingItem` | `clothing_items` | Garments; FK user + category; fashion_metadata JSON |
| `Outfit` | `outfits` | Looks |
| `OutfitItem` | `outfit_items` | Join outfit↔clothing |
| `CalendarEvent` | `calendar_events` | Plans + optional outfit link |
| `AIConversation` | `ai_conversations` | Adèle threads + `session_state` JSON |
| `AIMessage` | `ai_messages` | Messages + `structured_payload` JSON |
| `Event` | `events` | Append-only event store |

## `User` relationships
- `clothing_items`, `outfits`, `ai_conversations` — CASCADE + `passive_deletes=True`.
- `calendar_events` — `passive_deletes=False` because SQL Server FK is NO ACTION (comment in model).

## `ClothingItem` highlights
- UUID PK; indexes on user; composite index `(user_id, name)`.
- `category_id` FK `ondelete="NO ACTION"` (SQL Server has no RESTRICT; Azure cascade-path limits documented in comments).
- `outfit_items` with `passive_deletes=False` so ORM deletes join rows before clothing delete.

## `Event` highlights
- Unique `(aggregate_type, aggregate_id, version)`.
- Indexes for aggregate and user/time.
- `payload` + `metadata` JSON; `user_id` SET NULL on user delete.
- Docstring: never updated/deleted by application code.

---

# Chapter 13 — Relationships (mental ER)

```text
User 1──* ClothingItem *──1 Category
User 1──* Outfit 1──* OutfitItem *──1 ClothingItem
User 1──* CalendarEvent *──0..1 Outfit
User 1──* AIConversation 1──* AIMessage
User 0..1──* Event (audit / ES)
```

**Defense line:** “Join entity `OutfitItem` models many-to-many between outfits and clothing with room for ordering/metadata if extended.”

---

# Chapter 14 — Alembic

## Technology pause: Alembic
| | |
|--|--|
| Problem | Versioned, reproducible schema changes |
| How | Revision scripts with `upgrade()`/`downgrade()`; `alembic_version` table |
| Why | SQLite and Azure must share history |
| Alternatives | `create_all` only — no evolution story |

## This project’s revisions
`0001_initial_schema` → … → `0008_calendar_events` → `0009_event_store` → `0010_event_store_versioning`.

Config: `backend/alembic.ini`, `backend/alembic/env.py` (batch mode for SQLite; URL escaping for ODBC).

**Command:** `cd backend && alembic upgrade head`

### Typical questions
- What does `upgrade head` do? Applies all unapplied revisions in order.  
- Can we edit old revisions in production? Prefer new revisions; rewriting history breaks deployed DBs.

---

# Chapter 15 — SQLite vs Azure SQL

## Technology pause: Dual database
Settings detect dialect via `app.database.dialects` (`is_sqlite_url`, `is_sql_server_url`, `normalize_database_url` adds ODBC Driver 18 + TrustServerCertificate defaults).

## Real incompatibilities fixed in this codebase (say these)
1. **No `ON DELETE RESTRICT`** — use `NO ACTION`.  
2. **SQL Server error 1785** multiple cascade paths — e.g. `outfit_items.clothing_item_id` and `calendar_events.user_id` weakened; ORM compensates with explicit deletes / `passive_deletes=False`.  
3. **Boolean filters** — prefer `== True` over `.is_(True)` producing `IS 1`.  
4. **GROUP BY** — conversation list originally grouped only by PK while selecting all columns → SQL Server error 8120; fixed with scalar subquery in `ConversationRepository.build_list_conversations_statement`.  
5. **Alembic batch** only for SQLite.

## Migration tool
`scripts/migrate_sqlite_to_azure.py` — idempotent PK skip, transactions, query_only on SQLite, verification.

---

# Chapter 16 — Repository Pattern

## Technology pause
| | |
|--|--|
| Problem | Hide SQL behind an interface; services stay persistence-agnostic |
| How | Classes in `backend/app/repositories/` take `Session` |
| Why | Testability; dual dialect quirks localized |
| Alternatives | Active Record on models — mixes persistence into domain |

## Repositories present
`UserRepository`, `CategoryRepository`, `ClothingItemRepository`, `OutfitRepository`, `CalendarEventRepository`, `ConversationRepository`, `EventRepository`.

### Example responsibility
`ClothingItemRepository` — filters (`ClothingItemFilters`), sorting, color alias matching, aggregates for analytics.

`ConversationRepository.list_by_user` — scalar subquery message counts (SQL Server safe).

---

# Chapter 17 — Service Layer

## Services present
`AuthService`, `CategoryService`, `ClothingItemService`, `OutfitService`, `CalendarEventService`, `EventStoreService`, plus AI services under `backend/app/ai/services/` (`AdelleService`, `ConversationService`, …).

## Role
Orchestrate validation, hashing, event append, image save, multi-repository operations. **Called by CQRS handlers**, not by desktop.

### AuthService.login (remember)
Authenticate → JWT → append `USER_LOGGED_IN` event (best-effort; event append failures can return `None` logged).

---

# Chapter 18 — CQRS

## Technology pause: CQRS
| | |
|--|--|
| Problem | Separate write intentions from reads; avoid fat controllers |
| How here | Dataclass/command objects + `CommandDispatcher`/`QueryDispatcher` registry |
| Why | Project architecture; test `test_api_cqrs_coverage.py` enforces routers take dispatchers |
| Alternatives | Anemic services called directly from routes — older style in early drafts |
| Exempt | `GET /health` only |

## Dispatchers
`CommandDispatcher.register` / `execute` — `TypeError` if missing handler.  
Same pattern for queries.

## Registration (`cqrs/registration.py`)
Commands include: auth (register/login/password/profile/avatar), categories CRUD, clothing CRUD/favorite/image/reanalyze/metadata, outfits CRUD/items/favorite, calendar CRUD, conversations create/delete/rename/`SendMessageCommand`.

Queries include: current user, categories, wardrobe/search/clothing, outfits, calendar, conversations list/get, dashboard analytics.

## Login CQRS chain
`LoginUserCommand` → handler → `AuthService.login`.

## Send message CQRS
`SendMessageCommand` → handler → `AdelleService.send_message`.

---

# Chapter 19 — Event Sourcing

## Technology pause
| | |
|--|--|
| Problem | Auditability + reconstruct state from events; concurrency via versions |
| How | Append-only `events` table; aggregates apply events; projections update read models |
| Why Assorté | ClothingItem & Outfit use ES as source of truth (per EVENT docs + `EventStoreService.save_aggregate`) |
| Auth events | Soft-audit via `append()` without full aggregate replay |

## Key types
- `Event` model — versioned unique constraint.  
- `AggregateRoot`, `ClothingItemAggregate`, `OutfitAggregate`.  
- `ClothingItemProjection`, `OutfitProjection`.  
- `ProjectionReplayService` in `events/replay.py`.  
- `ConcurrencyConflictError` → HTTP 409 path in API layer when wired.

## EventStoreService methods
- `append` — single event; optional OCC; **commits**; on failure logs and may return `None` (auth path).  
- `save_aggregate` — persist pending events + project.  
- Load aggregate by replaying events (see service remainder).

## Advantages
History; OCC; rebuild projections.

## Disadvantages
Complexity; dual write mental model (events + tables); auth append swallowing errors must be explained honestly.

### Defense phrasing
“Clothing and outfit writes go through aggregates and the event store with projections updating SQL read models. Auth also records events for audit but is not fully event-sourced for user profile state.”

---

## Part B checklist
- [ ] Name all 9 ORM models  
- [ ] Explain Azure cascade / GROUP BY fixes  
- [ ] Explain CQRS registration + health exemption  
- [ ] Distinguish full ES (clothing/outfit) vs audit append (auth)  
