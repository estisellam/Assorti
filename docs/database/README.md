# Database Documentation Index

Database design and migration documentation for Assorté.

## Root Documents

| Document | Description |
|----------|-------------|
| [`DATABASE.md`](../../DATABASE.md) | Database configuration, models, migrations |
| [`EVENT_SOURCING.md`](../../EVENT_SOURCING.md) | Event store, aggregates, projections, replay |

## Detailed Specifications

| Document | Description |
|----------|-------------|
| [`docs/05_Database_Design.md`](../05_Database_Design.md) | Entity design specification |
| [`docs/11_ERD.md`](../11_ERD.md) | Entity relationship diagram |

## Migrations

Alembic versions: `backend/alembic/versions/` (0001–0010)

## Key Paths

| Path | Purpose |
|------|---------|
| `backend/app/models/` | ORM models |
| `backend/app/repositories/` | Data access |
| `backend/app/database/database.py` | Engine and session factory |
| `backend/app/database/dialects.py` | PostgreSQL / SQLite / SQL Server URL helpers |
| `docker-compose.yml` | Local PostgreSQL (`assorti-postgres`) |
| `database/rag_vectors.json` | RAG vector store |
| `scripts/verify_cloud_database.py` | Connection + migration + smoke CRUD check |
