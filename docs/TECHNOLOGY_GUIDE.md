# Assorti — Technology Guide

| Field | Value |
|-------|-------|
| **Project** | Assorti |
| **Version** | MVP 1.0 |
| **Last Updated** | 2026-07-29 |

> **Related docs:** [Project Overview](PROJECT_OVERVIEW.md) · [Architecture Guide](ARCHITECTURE_GUIDE.md) · [Final Documentation](FINAL_PROJECT_DOCUMENTATION.md)

---

## Stack Summary

| Layer | Technology | Version / Notes |
|-------|------------|-----------------|
| Desktop UI | PySide6 (Qt for Python) | Native widgets, QSS styling |
| Desktop charts | QtCharts (via PySide6) | Dashboard analytics |
| Backend framework | FastAPI | Async REST API, OpenAPI |
| ORM | SQLAlchemy 2.0 | Declarative models |
| Migrations | Alembic | 9 versioned migrations |
| Validation | Pydantic v2 | Request/response schemas |
| Auth | python-jose + passlib | JWT bearer tokens |
| AI runtime | Ollama | Local LLM (llama3.2) |
| Embeddings | Ollama (nomic-embed-text) | RAG vector generation |
| Dev database | SQLite | Zero-config local dev |
| Prod database | SQL Server (Somee) | via pyodbc + ODBC Driver 18 |
| Containerization | Docker + Compose | Backend + Ollama services |
| CI | GitHub Actions | Lint (Ruff) + pytest |
| Testing | pytest | 97 test files |
| Linting | Ruff | CQRS and test scope in CI |

---

## Desktop — PySide6 and MVP

### Why PySide6?

| Rationale | Detail |
|-----------|--------|
| Native performance | Qt widgets render natively on macOS, Windows, Linux |
| Rich widget library | Tables, scroll areas, charts, dialogs out of the box |
| QSS styling | CSS-like stylesheets per module (`*.qss` files) |
| Python integration | Same language as backend; shared test infrastructure |
| No browser dependency | Unlike Electron; lower memory footprint |

### Desktop Structure

```
desktop/
├── app.py                  # Application entry point
├── main_window.py          # Shell window + sidebar navigation
├── core/                   # Navigation, session, API client
├── modules/                # 8 MVP feature modules
│   ├── auth/               # Login + register
│   ├── dashboard/          # Analytics + inspiration
│   ├── wardrobe/           # Clothing CRUD
│   ├── outfits/            # Outfit CRUD
│   ├── stylist/            # Adèle chat UI
│   ├── calendar/           # Event scheduling
│   └── profile/            # User settings
└── shared/                 # Reusable widgets, theme, locale
```

Each module follows **Model–View–Presenter**:

| Component | Responsibility | Example |
|-----------|---------------|---------|
| **Model** | Client-side state, DTOs | `wardrobe/model.py` |
| **View** | UI rendering, input capture | `wardrobe/view.py` |
| **Presenter** | Logic, API calls, view updates | `wardrobe/presenter.py` |

See [Architecture Guide — Desktop MVP](ARCHITECTURE_GUIDE.md#desktop-mvp-pattern).

---

## Backend — FastAPI and Clean Architecture

### Why FastAPI?

| Rationale | Detail |
|-----------|--------|
| Type-safe | Native Python type hints + Pydantic validation |
| Auto OpenAPI | Swagger UI at `/docs` for API exploration |
| Dependency injection | `Depends()` for repositories, services, AI components |
| Async-ready | Lifespan hooks, async endpoints where needed |
| Performance | Starlette-based; suitable for desktop client load |

### Layer Responsibilities

| Layer | Path | Role |
|-------|------|------|
| API (Controllers) | `backend/app/api/`, `backend/app/ai/routers/` | HTTP routing, auth guards, schema binding |
| CQRS | `backend/app/cqrs/` | Command/query dispatch to handlers → services |
| Services | `backend/app/services/` | Business logic, orchestration, event append |
| Repositories | `backend/app/repositories/` | SQLAlchemy queries and persistence |
| Models | `backend/app/models/` | ORM entity definitions |
| Schemas | `backend/app/schemas/`, `backend/app/ai/schemas/` | Pydantic DTOs |
| Core | `backend/app/core/` | Security, DI, exception handlers |

> **Important:** CQRS covers **all business domains**. Handlers delegate to existing services without duplicating business logic. AI outfit engine logic is **unchanged** (`SendMessageCommand` → `AdelleService`).

---

## Database — SQLAlchemy, Alembic, Dual Targets

### Why SQLAlchemy 2.0?

- Declarative ORM with type hints
- Dialect abstraction: same models for SQLite and SQL Server
- Session management via `get_db()` dependency

### Development vs Production

| Environment | Driver | Configuration |
|-------------|--------|---------------|
| Development | SQLite | `DATABASE_URL=sqlite:///./database/assorti.db` |
| Production (Somee) | SQL Server + pyodbc | `DATABASE_URL=mssql+pyodbc://...` |

Settings detection: `settings.is_sqlite`, `settings.is_sql_server` in `backend/app/config/settings.py`.

### Migrations (9 versions)

| Migration | Purpose |
|-----------|---------|
| `0001_initial_schema` | Users, categories, clothing items |
| `0002_update_clothing_item_fields` | Extended item metadata |
| `0003_categories_and_outfits_crud` | Outfits, outfit items |
| `0004_ai_message_structured_payload` | Structured AI responses |
| `0005_clothing_item_fashion_metadata` | Garment AI metadata |
| `0006_outfit_adele_metadata` | Adèle outfit metadata |
| `0007_conversation_session_state` | Conversation state |
| `0008_calendar_events` | Calendar events |
| `0009_event_store` | Append-only events table |

---

## AI — Ollama, RAG, Deterministic Engine

### Why Local Ollama?

| Rationale | Detail |
|-----------|--------|
| Privacy | User wardrobe data never sent to cloud LLMs |
| Cost | No per-token API charges |
| Offline-capable | Works without internet (after model pull) |
| Configurable | Model, temperature, context window via settings |

### AI Package Structure (21 packages)

```
backend/app/ai/
├── gateway/              # OllamaGateway — LLM HTTP client
├── services/             # AdelleService, intent detection, context builder
├── recommendation/       # Deterministic outfit engine (UNCHANGED)
├── fashion_intelligence/ # Modular outfit evaluators
├── fashion_reasoning/    # LLM reasoning agent
├── fashion_knowledge/    # Static knowledge modules
├── rag/                  # Vector store, embeddings, retriever
├── persona/              # Adèle identity and tone
├── prompts/              # Intent-specific templates
├── preference_learning/  # Learned user preferences
├── wardrobe_intelligence/# Dashboard analytics logic
├── wardrobe_index/       # Cached wardrobe provider for engine
├── intelligence/         # Color harmony, style scoring
├── garment_analysis/     # Photo metadata extraction
├── security/             # Prompt injection protection
├── cache/                # Wardrobe context caching
├── schemas/              # AI-specific Pydantic models
├── routers/              # Conversation REST endpoints
├── style_knowledge/      # Style profile registry
└── knowledge/            # Knowledge base utilities
```

### Hybrid AI Architecture

| Component | Type | Purpose |
|-----------|------|---------|
| Intent detector | Rule-based | Route user message to pipeline |
| Outfit engine | **Deterministic** | Generate outfit candidates from wardrobe |
| Fashion intelligence | Rule-based evaluators | Score and rank candidates |
| Fashion reasoning agent | LLM-assisted | Explain and refine selections |
| RAG retriever | Embedding + vector search | Inject fashion knowledge into prompts |
| AdelleService | Orchestrator | Pipeline dispatch, response validation |

---

## Event Sourcing

| Aspect | Implementation |
|--------|---------------|
| Storage | Versioned `events` table (`Event` model) |
| Service | `EventStoreService` — load/save aggregates, soft audit append |
| Pattern | Append-only Event Store as source of truth for ClothingItem + Outfit |
| Projections | `clothing_items` / `outfits` tables rebuilt via projectors + replay |
| Concurrency | Sequential `version` per aggregate; stale writes rejected |

Domain events and aggregates live under `backend/app/events/`. Auth events remain soft audit appends. See [`EVENT_SOURCING.md`](../EVENT_SOURCING.md).

---

## CQRS (Structural Separation)

| Side | Path | Examples |
|------|------|----------|
| Commands | `backend/app/cqrs/commands/` | `CreateClothingCommand`, `SaveOutfitCommand` |
| Queries | `backend/app/cqrs/queries/` | `GetWardrobeQuery`, `GetDashboardAnalyticsQuery` |
| Handlers | `backend/app/cqrs/handlers/` | Delegate to `ClothingItemService`, `OutfitService` |
| Dispatchers | `backend/app/cqrs/dispatchers/` | Route command/query objects to handlers |

Wired via FastAPI DI in `backend/app/core/dependencies.py`.

---

## Docker and Deployment

### docker-compose.yml

Only Ollama is containerized. The FastAPI backend and desktop client run locally.

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| `ollama` | `ollama/ollama:latest` | 11434 | Local LLM |

Volume: `ollama_data`.

Host backend connects via `OLLAMA_BASE_URL=http://127.0.0.1:11434` (gateway pattern unchanged).

---

## GitHub and CI

| Item | Detail |
|------|--------|
| Repository | [github.com/estisellam/Assorti](https://github.com/estisellam/Assorti.git) |
| CI workflow | `.github/workflows/ci.yml` |
| Triggers | Push/PR to `main`, `master` |
| Steps | Python 3.12 setup → pip install → Ruff lint → pytest |
| Test scope | All tests except Ollama-dependent integration tests |

---

## Testing Stack

| Tool | Usage |
|------|-------|
| pytest | Unit and integration tests (97 files) |
| conftest.py | Shared fixtures (`tests/`, `tests/desktop/`, `tests/cqrs/`) |
| PYTHONPATH | `backend:desktop` for cross-layer imports |

Critical regression suites:
- `tests/ai/test_outfit_engine_regression.py`
- `tests/ai/test_outfit_refinement.py`
- `tests/ai/test_intent_detector.py`
- `tests/cqrs/test_cqrs_dispatchers.py`

See [`TESTING.md`](../TESTING.md) and [`docs/PIV/TestingStrategy.md`](PIV/TestingStrategy.md).

---

## Dependency Injection

All backend components are wired through FastAPI `Depends()` in `backend/app/core/dependencies.py`:

```python
# Simplified dependency chain
get_db → get_*_repository → get_*_service → get_*_dispatcher
get_ollama_gateway → get_adelle_service
get_vector_store → get_knowledge_retriever → get_adelle_service
```

Singletons: `_vector_store`, `_wardrobe_context_cache`, `_wardrobe_index_cache`, `_knowledge_document_ingester`.

---

## Technology Decision Summary

| Decision | Chosen | Alternative Considered | Why Chosen |
|----------|--------|----------------------|------------|
| Desktop framework | PySide6 | Electron, Tkinter | Native UI, QtCharts, professional look |
| Backend framework | FastAPI | Flask, Django | Type safety, DI, OpenAPI |
| LLM provider | Ollama (local) | OpenAI API | Privacy, no cloud dependency |
| Dev database | SQLite | PostgreSQL | Zero setup for development |
| Prod database | SQL Server (Somee) | PostgreSQL | University hosting requirement |
| Outfit engine | Deterministic rules | Pure LLM generation | Reproducible, testable, wardrobe-grounded |
| Architecture (desktop) | MVP | MVVM, MVC | Clear separation; views stay thin |
| Architecture (backend) | MVC + full CQRS | Services called from controllers | University MVC/CQRS requirement |
| Event storage | Full Event Sourcing (Clothing/Outfit) | Audit-only | University ES requirement; projections keep API stable |
| Containerization | Docker Compose (Ollama only) | Manual setup | Ollama in Docker; app runs locally per university requirement |

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-07-29 | Initial technology guide |
