# Deployment

Assorté runs as a **local desktop client** connected to a **FastAPI backend**. Both can run on the same machine during development.

---

## Prerequisites

- Python 3.12
- Ollama (for Adèle AI features)
- ODBC Driver 18 for SQL Server (production only)

---

## Environment Configuration

Copy `.env.example` to `.env` at the project root:

```bash
cp .env.example .env
```

Key variables:

| Variable | Default | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | `sqlite:///./database/assorti.db` | Database connection |
| `BACKEND_HOST` | `127.0.0.1` | API bind address |
| `BACKEND_PORT` | `8000` | API port |
| `API_BASE_URL` | `http://127.0.0.1:8000/api/v1` | Desktop client target |
| `SECRET_KEY` | (change in prod) | JWT signing |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | LLM endpoint |
| `OLLAMA_MODEL` | `llama3.2` | Chat model |

---

## Backend

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run migrations

```bash
cd backend
alembic upgrade head
```

### Start server

```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or from project root with module path:

```bash
PYTHONPATH=backend uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health check: `GET http://127.0.0.1:8000/api/v1/health`

---

## Ollama

Adèle requires a running Ollama instance with the configured models. For local development, run Ollama in Docker and keep the backend on the host:

```bash
docker compose up -d
docker exec -it assorti-ollama ollama pull llama3.2
docker exec -it assorti-ollama ollama pull nomic-embed-text
```

The backend uses the existing gateway with `OLLAMA_BASE_URL=http://127.0.0.1:11434` (default in `.env.example`).

Alternatively, install Ollama natively:

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
ollama serve
```

Without Ollama, non-AI endpoints work; conversation endpoints will fail at LLM completion.

---

## Desktop Client

```bash
PYTHONPATH=desktop python desktop/app.py
```

The client reads `API_BASE_URL` from `.env` and stores JWT tokens via `desktop/core/auth_session.py`.

---

## Production Database — Somee SQL Server

Assorté is fully deployable on **Somee SQL Server**. Local development keeps the SQLite default; production switches solely via `DATABASE_URL`.

### Prerequisites

1. Somee SQL Server database (host, name, user, password)
2. [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server) on the backend host
3. Python package `pyodbc` (from `requirements.txt`)

### Configure `.env`

```env
ENVIRONMENT=production
DATABASE_URL=mssql+pyodbc://USERNAME:publication-user-0001@example.com/DATABASE_NAME?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes
SECRET_KEY=<strong-random-key>
```

URL-encode special characters in the password. Never commit real credentials.

Settings helpers: `settings.is_sql_server`, `settings.database_dialect` in `backend/app/config/settings.py`.

### Migrate schema

```bash
cd backend
alembic upgrade head
alembic current
```

### Validate

```bash
PYTHONPATH=backend python scripts/verify_cloud_database.py
```

Expected output includes connection verified, migrations succeeded, schema present, and smoke CRUD OK.

### Start backend

```bash
PYTHONPATH=backend uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Desktop UI and REST routes are unchanged; only the persistence backend switches.

---

## Static Files

Clothing item uploads are stored under `uploads/clothing-items/` and served at `/uploads/`. Ensure this directory is writable and persisted across deployments.

RAG vectors persist to `database/rag_vectors.json` (configurable via `RAG_VECTOR_STORE_PATH`).

---

## CORS

Default CORS origins include `localhost:5173` and `localhost:8000`. Adjust `CORS_ORIGINS` in `.env` for production frontends.

---

## Docker Compose (Ollama only)

Only Ollama runs in Docker. The FastAPI backend and desktop client run locally on the host.

```bash
docker compose up
```

### Services

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| `ollama` | `ollama/ollama:latest` | 11434 | Local LLM for Adèle |

### Volumes

| Volume | Mount | Purpose |
|--------|-------|---------|
| `ollama_data` | `/root/.ollama` | Downloaded models |

### Backend connection

Set in `.env` (default in `.env.example`):

```env
OLLAMA_BASE_URL=http://127.0.0.1:11434
```

Start the backend on the host after Ollama is running:

```bash
cd backend
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

After first Ollama start, pull models:

```bash
docker exec -it assorti-ollama ollama pull llama3.2
docker exec -it assorti-ollama ollama pull nomic-embed-text
```

### Files

- `docker-compose.yml` — Ollama service only

---

## Not Yet Implemented

- Automated production deployment scripts
- HTTPS termination (expected at reverse proxy level)

---

## CI/CD

GitHub Actions workflow (`.github/workflows/ci.yml`) runs on every push and pull request:

- Ruff lint on CQRS modules
- pytest (excluding Ollama integration tests)

---

## Related Documentation

- [`DATABASE.md`](DATABASE.md) — database setup
- [`API.md`](API.md) — endpoint reference
- [`docs/deployment/README.md`](docs/deployment/README.md) — deployment doc index
