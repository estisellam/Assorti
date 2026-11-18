# Assorté Architecture Summary

Assorté is a client–server desktop application: a **PySide6 MVP client** talks to a **FastAPI backend** over REST. The backend follows clean architecture with distinct layers; the AI subsystem lives under `backend/app/ai/` and is wired through dependency injection.

For the full architectural specification, see [`docs/04_Architecture.md`](docs/04_Architecture.md).

---

## System Layers

```
Desktop (PySide6 MVP)  ←→  REST API (Controllers)  ←→  CQRS  ←→  Services  ←→  Repositories  ←→  Database
                                    ↓
                              AI Module (Adèle)
                                    ↓
                              Ollama Gateway + RAG
```

| Layer | Path | Responsibility |
|-------|------|----------------|
| **Controllers** | `backend/app/api/`, `backend/app/ai/routers/` | HTTP routing (MVC), auth, request/response schemas |
| **CQRS** | `backend/app/cqrs/` | Command/query dispatchers and handlers (delegate to services) |
| **Services** | `backend/app/services/` | Business logic, orchestration, event store append |
| **Repositories** | `backend/app/repositories/` | Data access and persistence |
| **Models** | `backend/app/models/` | SQLAlchemy ORM entities |
| **Schemas** | `backend/app/schemas/`, `backend/app/ai/schemas/` | Pydantic validation and serialization |
| **AI** | `backend/app/ai/` | Intent detection, outfit engine, RAG, persona, prompts |
| **Core** | `backend/app/core/` | Dependencies, security, exception handlers |
| **Desktop** | `desktop/modules/` | MVP modules (view / presenter / model per feature) |

Backend controllers implement **MVC**; desktop modules implement **MVP**. See [`MVC.md`](MVC.md) and [`CQRS.md`](CQRS.md).

**Examiner documentation:** [`docs/FINAL_PROJECT_DOCUMENTATION.md`](docs/FINAL_PROJECT_DOCUMENTATION.md) | [`docs/ARCHITECTURE_GUIDE.md`](docs/ARCHITECTURE_GUIDE.md)

---

## Desktop — MVP Pattern

Each feature module under `desktop/modules/` follows **Model–View–Presenter**:

| Module | Path | Purpose |
|--------|------|---------|
| Auth | `desktop/modules/auth/` | Login, registration |
| Dashboard | `desktop/modules/dashboard/` | Wardrobe analytics, daily inspiration |
| Wardrobe | `desktop/modules/wardrobe/` | Clothing item management |
| Outfits | `desktop/modules/outfits/` | Saved outfit CRUD |
| Stylist (Adèle) | `desktop/modules/stylist/` | AI conversation UI |
| Calendar | `desktop/modules/calendar/` | Outfit/event scheduling |
| Profile | `desktop/modules/profile/` | User profile and settings |

Shared UI primitives live in `desktop/shared/`. Navigation is managed by `desktop/core/navigation.py` and `desktop/main_window.py`.

See [`MVP.md`](MVP.md) and [`MICROFRONTENDS.md`](MICROFRONTENDS.md) for desktop patterns.

---

## Backend — MVC Controllers + CQRS

API controllers validate requests and dispatch **Commands** (writes) or **Queries** (reads). Handlers delegate to services; controllers never call services directly. See [`CQRS.md`](CQRS.md).

Write and read persistence still flow through **services** and **repositories**. Clothing/Outfit writes are event-sourced (see Event Sourcing).

---

## AI Module

The AI stack is isolated under `backend/app/ai/`:

- **Gateway** — `OllamaGateway` (`backend/app/ai/gateway/`)
- **Intent detection** — rule-based routing (`backend/app/ai/services/intent_detector.py`)
- **Outfit engine** — deterministic candidate generation and refinement (`backend/app/ai/recommendation/`)
- **Fashion intelligence** — modular evaluators (`backend/app/ai/fashion_intelligence/`)
- **RAG** — knowledge retrieval (`backend/app/ai/rag/`)
- **Persona** — Adèle identity and conversation style (`backend/app/ai/persona/`)
- **Prompts** — intent-specific templates (`backend/app/ai/prompts/`)

See [`AI_ARCHITECTURE.md`](AI_ARCHITECTURE.md) for the full pipeline.

---

## Event Sourcing

The Event Store is the **source of truth** for ClothingItem and Outfit aggregates. Commands append versioned events; SQL tables are projections used by the API. Auth still emits soft audit events into the same store. See [`EVENT_SOURCING.md`](EVENT_SOURCING.md).

---

## Related Documentation

| Topic | Document |
|-------|----------|
| Full architecture spec | [`docs/04_Architecture.md`](docs/04_Architecture.md) |
| Database design | [`docs/05_Database_Design.md`](docs/05_Database_Design.md), [`DATABASE.md`](DATABASE.md) |
| API routes | [`docs/06_API_Specification.md`](docs/06_API_Specification.md), [`API.md`](API.md) |
| AI decisions | [`AI_DECISIONS.md`](AI_DECISIONS.md) |
| Outfit engine phases | [`docs/15_Outfit_Engine_Phase1.md`](docs/15_Outfit_Engine_Phase1.md) – [`docs/20_Outfit_Engine_Phase5.md`](docs/20_Outfit_Engine_Phase5.md) |
| PIV documentation | [`docs/PIV/`](docs/PIV/) |

---

## Critical Constraints

The following subsystems are production-critical and must not regress:

1. **Outfit engine** — deterministic candidate generation, slot completion, and scoring
2. **Outfit refinement** — follow-up requests that modify or regenerate looks
3. **Conversation routing** — intent detection and pipeline dispatch in `AdelleService`

Changes to these paths require regression tests under `tests/ai/`.
