# Assorti · Assorté

Assorti is a personal wardrobe application with clothing uploads, saved outfits, calendar planning, wardrobe analytics and Adèle, a conversational stylist. A FastAPI backend serves three independent clients: an Expo mobile app, a React web app and a PySide6 desktop app.

Adèle combines the existing deterministic outfit engine, fashion rules, wardrobe context and optional Ollama inference. Vision analysis, embeddings and remote provider adapters exist; their availability depends on configuration and installed services. Remote providers can send data outside the machine. No MCP server is implemented.

**Publication status:** cleanup safeguards are in place, but historical media, vector snapshots and environment data still require owner review. See private publication checklist. This repository is not currently cleared for public publication or production deployment.

## Components and stack

| Path | Purpose |
| --- | --- |
| `backend/app/` | FastAPI/Pydantic API, JWT auth, CQRS/services/repositories, SQLAlchemy, Adèle and styling |
| `backend/alembic/` | Alembic migrations; PostgreSQL, SQLite and SQL Server support in database code |
| `mobile/` | React Native/Expo, TypeScript, localization and accessibility |
| `frontend/` | Independent React 19/TypeScript/Vite web client |
| `desktop/` | Python/PySide6 desktop client; launch `desktop/app.py` |
| `tests/`, `scripts/` | Existing regression suites, measurement and migration utilities |
| `deploy/` | Existing beta Docker/Caddy package with unresolved release/restore gates |
| `docs/` | Architecture, development, deployment and maintenance guides |

Working import roots and application paths are intentionally preserved. Local `database/`, `backend/database/`, `uploads/`, benchmark output and model stores are private runtime data, not distributable source assets.

## Prerequisites

- Python 3.11+; 3.12 is the documented development target. The existing local venv may use an older interpreter: check `python --version`.
- Node matching `mobile/package.json`: supported Node 22.13+, 24.3+, or 26 (the repository currently uses Expo 58). Use the package manifest as the exact engines constraint. Web and mobile have separate lockfiles.
- Ollama only for live chat/Vision/embedding features. Use your existing model installation; offline validation requires no model downloads or paid API.
- PostgreSQL or SQL Server/ODBC Driver 18 only if selecting those database backends. SQLite is the example setup.

## Install and configure

From the repository root, in a fresh checkout:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Use `requirements.txt` for full development setup; `pyproject.toml` currently has a smaller dependency list and is not a complete runtime substitute. Linux Qt/ODBC prerequisites may be needed for the full desktop/database dependency set.

Create environment files **only when they do not already exist**:

```sh
[ -e .env ] || cp .env.example .env
[ -e frontend/.env.local ] || cp frontend/.env.example frontend/.env.local
[ -e mobile/.env ] || cp mobile/.env.example mobile/.env
```

Edit your private root `.env`: replace the `SECRET_KEY` placeholder with a locally generated random signing secret. The example uses SQLite; do not change an existing database URL or overwrite an existing environment as part of setup. Review `OLLAMA_BASE_URL`, chat/Vision/embedding model names and provider selections against your installed services. `VISION_PROVIDER=none` disables Vision; fashion reasoning defaults to the existing deterministic provider. Ordinary backend startup still attempts Ollama chat warmup.

The backend does **not** create tables on startup. For a fresh local SQLite database, set the same `DATABASE_URL` for the migration and backend, then initialize the schema from the repository root:

```sh
export DATABASE_URL="sqlite:///./database/assorti.db"
PYTHONPATH=backend python -m alembic -c backend/alembic.ini upgrade head
```

This writes to the configured database. Back up and review migrations before applying them to any existing database. No existing database was migrated by cleanup.

## Run

Backend, from repository root:

```sh
PYTHONPATH=backend python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

API schema: `http://127.0.0.1:8000/docs`; health: `/api/v1/health`. Local root Compose offers PostgreSQL and Ollama services only. If needed, start an existing configured service with `docker compose up -d postgres` or `docker compose up -d ollama`; do not create duplicate Ollama stores or download models just for checks.

Web, in a separate terminal:

```sh
cd frontend
[ -e .env.local ] || cp .env.example .env.local
npm ci
npm run dev
```

`frontend/.env.local` sets `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1`. Open `http://127.0.0.1:5173/register` to create an account; registration signs in automatically and redirects to the dashboard. `/login` is available for returning users.

Mobile, using a supported Node runtime:

```sh
cd mobile
[ -e .env ] || cp .env.example .env
npm ci
npm start
```

Set `EXPO_PUBLIC_API_URL` in `mobile/.env`. On a physical phone use your own reachable LAN host, bind the backend appropriately and review CORS/network access. Android emulator fallback is `10.0.2.2`; iOS simulator fallback is loopback. Release builds require an explicit HTTPS API URL. Public Expo variables must never contain secrets. `npm run web` runs the Expo web target, separate from `frontend/`.

Desktop, from root:

> **Desktop client: frozen** — it is not maintained and will receive no new features; it is kept for reference.

```sh
PYTHONPATH=desktop python desktop/app.py
```

Desktop reads `API_BASE_URL` from its process environment, with a loopback default; export it explicitly when using a different server. It does not automatically load root `.env`.

There is no MCP startup command because no MCP server exists.

## Validate

With existing dependencies installed:

```sh
python scripts/validate_offline.py --smoke
python scripts/validate_offline.py
python scripts/validate_offline.py --qa
python -m ruff check backend/app/cqrs tests/cqrs scripts/validate_offline.py --ignore E501
(cd frontend && npm run build)
(cd mobile && ./node_modules/.bin/tsc --noEmit)
docker compose config --quiet
python tests/deployment/validate_compose.py
```

The offline runner uses temporary storage, an in-memory database, disabled opt-in network/PG checks and excludes `integration` tests. The startup smoke test mocks Ollama warmup. Skipped live-service tests are not passes. Check the private validation notes for actual results and limits.

## Production VPS (Ubuntu 24.04)

A Hetzner CX22 (2 vCPU, 4 GB RAM, 40 GB disk) or an equivalent Ubuntu 24.04 server can run the production Compose stack. Ollama runs on the host. Leave port 11434 closed in the Hetzner firewall; allow SSH, 80, and 443.

1. On the new server, as root:

```sh
curl -fsSL https://raw.githubusercontent.com/estisellam/Assorti/beta-launch/scripts/setup_vps.sh | bash
```

The script installs Docker Engine and the Compose plugin, clones `beta-launch` into `/opt/assorti`, copies `.env.example` to `.env` when `.env` is missing, installs Ollama, pulls `gemma3:4b`, and checks `http://127.0.0.1:11434`. It also adds 4 GB of swap when the machine has none. It does not overwrite an existing `.env`.

2. Edit `/opt/assorti/.env`. Replace `SECRET_KEY`, `POSTGRES_PASSWORD`, and `DATABASE_URL` with real values, and set `CORS_ORIGINS`, `PUBLIC_WEB_URL`, and `VITE_API_BASE_URL` to the public site. The script sets `OLLAMA_BASE_URL=http://ollama.internal:11434` and `OLLAMA_MODEL=gemma3:4b`. Do not commit `.env`.

3. Start the app from `/opt/assorti`:

```sh
docker compose --env-file .env -f docker-compose.prod.yml up -d --build
```

4. Confirm the API and Ollama:

```sh
curl -fsSk https://127.0.0.1/api/v1/health
curl -fsS http://127.0.0.1:11434/api/tags
ENV_FILE=.env bash scripts/check_vps_health.sh
```

`GET /api/v1/health` must report `"status": "healthy"`. The Ollama tag list must include `gemma3:4b`. `scripts/check_vps_health.sh` checks both, and it also calls Ollama from inside the backend container.

## Troubleshooting

- Backend import fails: run from root with `PYTHONPATH=backend` and the activated Python environment; install from `requirements.txt`.
- Login/health fails: verify the intended database is available and migrated; root Compose does not start the API. Relative SQLite URLs resolve under `backend/`, while root `.env` is read from repository root.
- First AI request stalls: verify your existing Ollama endpoint/model names and memory budget. Do not start another inference runtime blindly.
- Phone cannot connect: loopback on a phone points to the phone. Set your development API host and restart Metro after environment changes.
- Expo Node preflight fails: select a Node runtime satisfying `mobile/package.json` before `npm start`.

## Documentation and licensing

[Architecture](docs/architecture.md) · [Development](docs/development.md) · [Deployment](docs/deployment.md) · [Audit](private review material) · [Cleanup report](private review material)

Root uppercase design documents and existing topic guides remain available as historical/deeper references. Screenshots under `docs/images/` require privacy and asset-rights review before publication.

No license has been selected. Public availability alone does not grant a general license to reuse, modify or redistribute this code. The owner must choose licensing terms before a license file is added.
## Publication and licensing status

This repository is a sanitized source snapshot prepared for review. It contains no intended user uploads, local databases, environment files, RAG vector snapshots, or benchmark output. Review `PUBLICATION_REPORT.md` and independently verify the exported files before publishing.

No license has been selected. All rights are reserved; public availability does not grant permission to use, modify, or redistribute this project. Do not treat this repository as production-ready without completing the deployment and restore checks documented in `private review material`.

## API host placeholders

The checked-in `mobile/.env.example` uses `https://api.example.com` as a placeholder for a production HTTPS API. Replace it with a host you control before deployment. `frontend/.env.example` retains its local-development address and documents the same production placeholder. Beta deployment configuration reads `BETA_DOMAIN` from private deployment configuration. Use `<BETA_HOST>` as a placeholder in any public-facing example; never commit the actual beta hostname.
