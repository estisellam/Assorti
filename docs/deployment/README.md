# Deployment Documentation Index

Deployment and runtime configuration for Assorté.

## Root Documents

| Document | Description |
|----------|-------------|
| [`DEPLOYMENT.md`](../../DEPLOYMENT.md) | Backend, desktop, Ollama, production DB |

## Configuration

| File | Purpose |
|------|---------|
| [`.env.example`](../../.env.example) | Environment variable template |
| [`backend/app/config/settings.py`](../../backend/app/config/settings.py) | Settings class |

## Components

| Component | Start command |
|-----------|---------------|
| Backend | `uvicorn app.main:app --host 127.0.0.1 --port 8000` |
| Desktop | `python desktop/app.py` |
| Ollama (Docker) | `docker compose up` then pull models in `assorti-ollama` |
| Ollama (native) | `ollama serve` (with `llama3.2`, `nomic-embed-text`) |
| Migrations | `cd backend && alembic upgrade head` |

## Production Database

SQL Server on Somee — see `DATABASE_URL` example in `.env.example`.
