# Database

Assorté uses **SQLAlchemy 2.0** with **Alembic** migrations. The engine is selected automatically from `DATABASE_URL`:

| Environment | Engine | `DATABASE_URL` example |
|-------------|--------|------------------------|
| Local (default) | PostgreSQL (Docker) via **psycopg2** | `postgresql+psycopg2://assorti:assorti_pass@localhost:5432/assorti_db` |
| Tests | SQLite in-memory | `sqlite:///:memory:` |
| Optional / legacy | SQL Server via **pyodbc** | `mssql+pyodbc://USER:PASS@HOST/DB?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes` |

No credentials are hard-coded in application code. Copy `.env.example` → `.env` and set values locally. Defaults match the Docker Postgres service.

---

## Configuration

| Component | Path |
|-----------|------|
| Settings | `backend/app/config/settings.py` (`database_url`, `is_postgresql`, `is_sqlite`, `is_sql_server`, `database_dialect`) |
| Engine / sessions | `backend/app/database/database.py` |
| Dialect helpers | `backend/app/database/dialects.py` |
| Alembic env | `backend/alembic/env.py` |
| Docker Postgres | `docker-compose.yml` (`postgres` service) |

Behavior:

- **PostgreSQL** — default engine; URL normalized to `postgresql+psycopg2://`; `QueuePool` with `pool_pre_ping`, `pool_size`, `max_overflow`, `pool_recycle`, and `pool_timeout`; `connect_timeout=10`.
- **SQLite** — relative paths resolve against the project root; parent directories are created automatically; `check_same_thread=False`. Used by unit tests.
- **SQL Server** (optional) — URL normalized to `mssql+pyodbc://` when needed; default ODBC Driver 18 + `TrustServerCertificate=yes` + login timeout; same QueuePool settings plus `fast_executemany`.

---

## Type mapping (portable)

| Concept | SQLAlchemy | PostgreSQL | SQLite | SQL Server |
|---------|------------|------------|--------|------------|
| UUID primary keys | `Uuid` | `UUID` | `CHAR(32)` / BLOB | `UNIQUEIDENTIFIER` |
| Booleans | `Boolean` | `BOOLEAN` | `INTEGER` 0/1 | `BIT` |
| JSON | `JSON` | `JSON` | JSON1 / TEXT | `NVARCHAR(max)` |
| DateTime (TZ) | `DateTime(timezone=True)` | `TIMESTAMP WITH TIME ZONE` | TEXT / NUMERIC | `DATETIMEOFFSET` / datetime2 |
| Cascades | `CASCADE` / `NO ACTION` / `SET NULL` | enforced | enforced when FKs on | SQL Server rejects `RESTRICT` and multiple cascade paths (error 1785); see migration notes |

ORM models use explicit `Boolean`, `Uuid`, and `JSON` so dialects stay aligned.

---

## ORM Models

| Model | Table | Path |
|-------|-------|------|
| `User` | `users` | `backend/app/models/user.py` |
| `Category` | `categories` | `backend/app/models/category.py` |
| `ClothingItem` | `clothing_items` | `backend/app/models/clothing_item.py` |
| `Outfit` | `outfits` | `backend/app/models/outfit.py` |
| `OutfitItem` | `outfit_items` | `backend/app/models/outfit_item.py` |
| `CalendarEvent` | `calendar_events` | `backend/app/models/calendar_event.py` |
| `AIConversation` | `ai_conversations` | `backend/app/models/ai_conversation.py` |
| `AIMessage` | `ai_messages` | `backend/app/models/ai_message.py` |
| `Event` | `events` | `backend/app/models/event.py` |

---

## Alembic Migrations

Location: `backend/alembic/versions/`

| Version | File | Changes |
|---------|------|---------|
| 0001 | `0001_initial_schema.py` | Users, clothing, outfits, AI tables |
| 0002 | `0002_update_clothing_item_fields.py` | Clothing fields + seed categories |
| 0003 | `0003_categories_and_outfits_crud.py` | Category ownership, outfit fields |
| 0004 | `0004_ai_message_structured_payload.py` | AI message JSON payload |
| 0005 | `0005_clothing_item_fashion_metadata.py` | Garment metadata |
| 0006 | `0006_outfit_adele_metadata.py` | Outfit Adèle metadata |
| 0007 | `0007_conversation_session_state.py` | Conversation session state |
| 0008 | `0008_calendar_events.py` | Calendar events |
| 0009 | `0009_event_store.py` | Event store table |
| 0010 | `0010_event_store_versioning.py` | Event versions + metadata |

Run migrations (uses `DATABASE_URL` from `.env`):

```bash
docker compose up -d postgres
cd backend
alembic upgrade head
alembic current
```

Offline SQL for review:

```bash
cd backend
alembic upgrade head --sql
```

Batch mode (`render_as_batch`) is enabled **only for SQLite**. PostgreSQL and SQL Server use native `ALTER TABLE`.

---

## Docker PostgreSQL setup

1. Start the database: `docker compose up -d postgres`
2. Install Python deps: `pip install -r requirements.txt` (includes `psycopg2-binary`)
3. Confirm `.env` contains:

```env
DATABASE_URL=postgresql+psycopg2://assorti:assorti_pass@localhost:5432/assorti_db
```

4. Apply schema: `cd backend && alembic upgrade head`
5. Start the API as usual. The desktop client is unchanged (`API_BASE_URL` still points at the backend).

Credentials match the `postgres` service in `docker-compose.yml` (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`).

---

## Somee SQL Server setup (optional)

1. Create an account and SQL Server database at [somee.com](https://www.somee.com/).
2. Note host, database name, username, and password from the Somee panel.
3. Install **ODBC Driver 18 for SQL Server** on the machine that runs FastAPI.
4. Install Python deps: `pip install -r requirements.txt` (includes `pyodbc`).
5. Set in `.env`:

```env
ENVIRONMENT=production
DATABASE_URL=mssql+pyodbc://USERNAME:publication-user-0001@example.com/DATABASE_NAME?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes
SECRET_KEY=<strong-random-key>
```

If the password contains `@`, `:`, `/`, or `#`, URL-encode it (e.g. `@` → `%40`).

6. Migrate schema, optionally copy SQLite data, then verify:

```bash
cd backend
alembic upgrade head
cd ..
PYTHONPATH=backend python scripts/migrate_sqlite_to_azure.py   # optional one-time data copy
PYTHONPATH=backend python scripts/verify_cloud_database.py
```

---

## SQLite → Azure data migration

One-time copy of application data from local SQLite into Azure SQL Server:

```bash
# Preview (no writes)
PYTHONPATH=backend python scripts/migrate_sqlite_to_azure.py --dry-run

# Execute (idempotent; safe to re-run)
PYTHONPATH=backend python scripts/migrate_sqlite_to_azure.py
```

Defaults:

| Flag / env | Default |
|------------|---------|
| `--source` / `SOURCE_DATABASE_URL` | `sqlite:///./database/assorti.db` |
| `--target` / `DATABASE_URL` | Azure `mssql+pyodbc://…` from `.env` |

Behavior: preserves UUIDs, FKs, timestamps, Event Store, projections, conversations; skips duplicate primary keys; never modifies SQLite; verifies every source PK exists on Azure after copy.

---

## Repositories

Data access lives in `backend/app/repositories/`. Services and CQRS handlers inject repositories via `backend/app/core/dependencies.py`.

---

## File Storage

Clothing images: `uploads/clothing-items/` (filesystem, not the SQL database).  
RAG vectors: `database/rag_vectors.json` (or `RAG_VECTOR_STORE_PATH`).

---

## Health Check

`GET /api/v1/health` uses `check_database_connection()` and works for every supported dialect.

---

## Related Documentation

- [`DEPLOYMENT.md`](DEPLOYMENT.md) — Somee + migration commands
- [`EVENT_SOURCING.md`](EVENT_SOURCING.md) — events table
- [`docs/05_Database_Design.md`](docs/05_Database_Design.md) — entity design
- [`docs/11_ERD.md`](docs/11_ERD.md) — ERD
