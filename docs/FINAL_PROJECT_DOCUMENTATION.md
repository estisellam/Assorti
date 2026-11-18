# Assorti — Final Project Documentation

| Field | Value |
|-------|-------|
| **Project** | Assorti (Assorté) |
| **Slogan** | Style. Organize. Inspire. |
| **Version** | MVP 1.0 |
| **Repository** | [github.com/estisellam/Assorti](https://github.com/estisellam/Assorti.git) |
| **Last Updated** | 2026-07-29 |

> **Related docs:** [Project Overview](PROJECT_OVERVIEW.md) · [Technology Guide](TECHNOLOGY_GUIDE.md) · [Architecture Guide](ARCHITECTURE_GUIDE.md) · [Presentation](PROJECT_PRESENTATION.md) · [University Requirements](UNIVERSITY_REQUIREMENTS.md)

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Architecture](#2-architecture)
3. [Technology Stack](#3-technology-stack)
4. [Desktop Architecture](#4-desktop-architecture)
5. [Backend Architecture](#5-backend-architecture)
6. [Database Architecture](#6-database-architecture)
7. [AI Architecture](#7-ai-architecture)
8. [Fashion Intelligence](#8-fashion-intelligence)
9. [Wardrobe Intelligence](#9-wardrobe-intelligence)
10. [Preference Learning](#10-preference-learning)
11. [RAG](#11-rag)
12. [Gateway](#12-gateway)
13. [Event Sourcing](#13-event-sourcing)
14. [CQRS](#14-cqrs)
15. [MVC](#15-mvc)
16. [MVP](#16-mvp)
17. [Repository Pattern](#17-repository-pattern)
18. [Service Layer](#18-service-layer)
19. [Dependency Injection](#19-dependency-injection)
20. [Authentication](#20-authentication)
21. [REST API](#21-rest-api)
22. [SQLAlchemy](#22-sqlalchemy)
23. [Alembic](#23-alembic)
24. [Docker](#24-docker)
25. [Ollama](#25-ollama)
26. [QtCharts](#26-qtcharts)
27. [GitHub](#27-github)
28. [PIV Methodology](#28-piv-methodology)
29. [PRD](#29-prd)
30. [Testing Strategy](#30-testing-strategy)
31. [Deployment](#31-deployment)
32. [Folder Structure](#32-folder-structure)
33. [Database Schema](#33-database-schema)
34. [API Endpoints](#34-api-endpoints)
35. [Desktop Modules](#35-desktop-modules)
36. [Backend Modules](#36-backend-modules)
37. [AI Modules](#37-ai-modules)
38. [Design Patterns](#38-design-patterns)
39. [University Requirements Mapping](#39-university-requirements-mapping)
40. [Challenges and Design Decisions](#40-challenges-and-design-decisions)

---

## 1. Project Overview

Assorti is an AI-powered desktop wardrobe management application. Users catalog clothing items, compose outfits, schedule events, and receive personalized styling guidance from **Adèle** — an intelligent fashion assistant powered by a local LLM.

| Metric | Value |
|--------|-------|
| Backend Python files | 278 (`backend/app/`) |
| Desktop Python files | 86 (`desktop/`) |
| Test files | 97 (`tests/`) |
| API endpoints | 40 |
| AI packages | 21 |
| Alembic migrations | 9 |
| Desktop screens | 8 |

See [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) for the full executive summary.

---

## 2. Architecture

Assorti follows a **client–server** architecture with strict layer separation:

```mermaid
flowchart LR
    Desktop["PySide6 MVP"] -->|REST| API["FastAPI MVC"]
    API --> CQRS["CQRS Dispatchers"]
    CQRS --> Services["Services"]
    Services --> Repos["Repositories"]
    Repos --> DB[("SQLite / SQL Server")]
    API --> AI["AdelleService"]
    AI --> Ollama["Ollama Gateway"]
    Services --> Events["EventStoreService"]
```

Full diagrams: [ARCHITECTURE_GUIDE.md](ARCHITECTURE_GUIDE.md)

---

## 3. Technology Stack

| Layer | Technology | Rationale |
|-------|------------|-----------|
| Desktop UI | PySide6 | Native widgets, QtCharts, QSS styling |
| Backend | FastAPI | Type-safe REST, DI, OpenAPI |
| ORM | SQLAlchemy 2.0 | Dialect abstraction (SQLite ↔ SQL Server) |
| Migrations | Alembic | Versioned schema evolution |
| Auth | JWT (python-jose) | Stateless bearer tokens |
| AI | Ollama (llama3.2) | Local, private LLM inference |
| Embeddings | Ollama (nomic-embed-text) | RAG vector generation |
| Dev DB | SQLite | Zero-config development |
| Prod DB | SQL Server (Somee) | University hosting |
| Containers | Docker Compose | Backend + Ollama |
| CI | GitHub Actions | Ruff + pytest |
| Testing | pytest | 97 test files |

Full details: [TECHNOLOGY_GUIDE.md](TECHNOLOGY_GUIDE.md)

---

## 4. Desktop Architecture

The desktop client uses **Model–View–Presenter (MVP)** across 8 feature modules.

### Module Structure

Each module in `desktop/modules/` contains:

| File | Role |
|------|------|
| `model.py` | Client-side state, DTOs, data structures |
| `view.py` | Qt widgets, layout, QSS styling — **no business logic** |
| `presenter.py` | API calls, state management, view updates |
| `*.qss` | Module-specific stylesheet |

### Navigation

`NavigationManager` in `desktop/core/navigation.py` registers route factories and manages view caching within `MainWindow`.

### Screens

| Screen | Module | Key Files |
|--------|--------|-----------|
| Login | `auth/` | `view.py`, `presenter.py` |
| Register | `auth/` | `register_view.py`, `register_presenter.py` |
| Dashboard | `dashboard/` | `view.py`, `presenter.py`, `chart_widgets.py` |
| Wardrobe | `wardrobe/` | `view.py`, `presenter.py` |
| Outfits | `outfits/` | `view.py`, `presenter.py` |
| Stylist (Adèle) | `stylist/` | `view.py`, `presenter.py`, `widgets.py` |
| Calendar | `calendar/` | `view.py`, `presenter.py`, `event_dialog.py` |
| Profile | `profile/` | `view.py`, `presenter.py` |

### Shared Components

`desktop/shared/` provides reusable widgets (buttons, cards, inputs, toast), theme constants, locale formatting, and Adèle portrait assets.

---

## 5. Backend Architecture

The backend follows **MVC** with controllers in the API layer:

```mermaid
flowchart TB
    Client --> Controllers["API Controllers<br/>app/api/"]
    Controllers --> Schemas["Pydantic Schemas"]
    Controllers --> CQRS["CQRS Dispatchers"]
    Controllers --> Services["Services"]
    CQRS --> Services
    Services --> Repositories["Repositories"]
    Repositories --> Models["ORM Models"]
    Models --> DB[("Database")]
    Services --> EventStore["EventStoreService"]
```

### Layer Rules

| Layer | Path | Calls | Never Calls |
|-------|------|-------|-------------|
| Controllers | `app/api/`, `app/ai/routers/` | Services, CQRS, schemas | Repositories |
| CQRS handlers | `app/cqrs/handlers/` | Services | Repositories, models |
| Services | `app/services/` | Repositories, event store | Controllers |
| Repositories | `app/repositories/` | ORM models | Services, controllers |

---

## 6. Database Architecture

### Dual-Target Strategy

| Environment | Driver | URL Pattern |
|-------------|--------|-------------|
| Development | SQLite | `sqlite:///./database/assorti.db` |
| Production | SQL Server (Somee) | `mssql+pyodbc://USER:PASS@HOST/DATABASE?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes` |

Detection: `settings.is_sqlite`, `settings.is_sql_server`, `settings.database_dialect` in `backend/app/config/settings.py`.  
Helpers: `backend/app/database/dialects.py`. Verify: `scripts/verify_cloud_database.py`.

### Connection Management

- Engine: `backend/app/database/database.py`
- Session factory via `get_db()` dependency
- Pool size: 5, max overflow: 10 (configurable)

---

## 7. AI Architecture

The AI subsystem spans 21 packages under `backend/app/ai/`. `AdelleService` orchestrates the full pipeline.

```mermaid
flowchart TB
    Message["User Message"] --> Safety["Prompt Safety"]
    Safety --> Intent["Intent Detector"]
    Intent -->|OUTFIT| Engine["Outfit Engine<br/>(deterministic)"]
    Intent -->|STYLE_QA| RAG["RAG + LLM"]
    Intent -->|ANALYSIS| Advisor["Wardrobe Advisor"]
    Engine --> FI["Fashion Intelligence"]
    FI --> LLM["Ollama Gateway"]
    RAG --> LLM
    Advisor --> LLM
    LLM --> Validate["Response Validator"]
    Validate --> Response["Structured Response"]
```

**Critical constraint:** The outfit engine (`backend/app/ai/recommendation/engine.py`) is deterministic and **unchanged** by CQRS or event sourcing changes.

Key orchestrator: `backend/app/ai/services/adelle_service.py` (~3,600 lines)

---

## 8. Fashion Intelligence

Modular evaluators score and rank outfit candidates:

| Evaluator | Path | Criteria |
|-----------|------|----------|
| Color theory | `fashion_intelligence/evaluators/color_theory.py` | Color harmony, contrast |
| Style theory | `fashion_intelligence/evaluators/style_theory.py` | Style coherence |
| Occasion | `fashion_intelligence/evaluators/occasion.py` | Dress code matching |
| Versatility | `fashion_intelligence/evaluators/versatility.py` | Item reuse potential |
| Texture | `fashion_intelligence/evaluators/texture.py` | Fabric pairing |
| User preference | `fashion_intelligence/evaluators/user_preference.py` | Learned preferences |
| Outfit balance | `fashion_intelligence/evaluators/outfit_balance.py` | Proportional composition |

Engine: `OutfitFashionIntelligenceEngine` in `fashion_intelligence/engine.py`

Pipeline: candidates → evaluators → weighted ranking → top selection → explanation builder

---

## 9. Wardrobe Intelligence

Provides read-only analytics for the dashboard:

| Component | Path | Purpose |
|-----------|------|---------|
| Service | `wardrobe_intelligence/service.py` | Analytics computation |
| Schemas | `wardrobe_intelligence/schemas.py` | Response DTOs |
| Goal effects | `wardrobe_intelligence/goal_effects.py` | Goal-based insights |
| Query handler | `cqrs/handlers/analytics_query_handler.py` | CQRS read path |
| Query | `cqrs/queries/analytics.py` | `GetDashboardAnalyticsQuery` |
| API | `api/wardrobe_analytics.py` | GET `/wardrobe/analytics` |
| Desktop | `desktop/modules/dashboard/analytics.py` | Chart data processing |

---

## 10. Preference Learning

Deterministic service that infers user preferences from behavior:

| Component | Path |
|-----------|------|
| Service | `preference_learning/service.py` |
| Schemas | `preference_learning/schemas.py` |
| Provider | `services/preference_learning_provider.py` |
| Learned provider | `services/learned_preferences_provider.py` |

Inputs: favorite items, saved outfits, conversation history.
Output: `LearnedPreferences` schema injected into wardrobe context.

Tests: `tests/ai/test_preference_learning.py`

---

## 11. RAG

Retrieval-Augmented Generation enriches Adèle's prompts with fashion knowledge.

```mermaid
flowchart LR
    Docs["Fashion Knowledge<br/>JSON documents"] --> Ingester["KnowledgeDocumentIngester"]
    Ingester --> Embed["OllamaEmbeddingService"]
    Embed --> Store["LocalVectorStore<br/>rag_vectors.json"]
    Query["User message"] --> Retriever["KnowledgeRetriever"]
    Retriever --> Embed
    Retriever --> Store
    Retriever --> Chunks["Top-K chunks"]
    Chunks --> Prompt["PromptBuilder"]
```

| Component | Path |
|-----------|------|
| Vector store | `ai/rag/vector_store.py` |
| Embedding service | `ai/rag/embedding_service.py` |
| Document ingester | `ai/rag/document_ingester.py` |
| Retriever | `ai/rag/retriever.py` |
| Schemas | `ai/rag/schemas.py` |

Configuration: `rag_top_k=5`, `rag_top_k_outfit=2`, `rag_vector_store_path=./database/rag_vectors.json`

---

## 12. Gateway

The gateway pattern abstracts the LLM provider:

| Component | Path |
|-----------|------|
| Base interface | `ai/gateway/base.py` |
| Ollama implementation | `ai/gateway/ollama_gateway.py` |
| Factory | `build_ollama_gateway()` |

```python
# Simplified interface
class LLMGateway:
    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse: ...
```

Configured via settings: `ollama_base_url`, `ollama_model`, `ollama_timeout_seconds`, `ollama_num_ctx`.

Swapping Ollama for another provider requires only a new gateway implementation — no changes to `AdelleService`.

---

## 13. Event Sourcing

The Event Store is the **source of truth** for ClothingItem and Outfit aggregates. SQL tables are read-model projections. See [`EVENT_SOURCING.md`](../EVENT_SOURCING.md).

| Component | Path |
|-----------|------|
| Event model | `models/event.py` (version + metadata) |
| Event types | `events/types.py` |
| Aggregates | `events/clothing_aggregate.py`, `outfit_aggregate.py` |
| Projections / replay | `events/projections.py`, `replay.py` |
| Repository | `repositories/event_repository.py` |
| Service | `services/event_store_service.py` |
| Migrations | `0009_event_store.py`, `0010_event_store_versioning.py` |

### Domain Event Types (ES)

`ClothingCreated`, `ClothingUpdated`, `ClothingDeleted`, `ClothingFavorited`, `OutfitCreated`, `OutfitUpdated`, `OutfitDeleted`, `OutfitItemAdded`, `OutfitItemRemoved`

Auth/conversation events (`UserRegistered`, `UserLoggedIn`, …) remain soft audit appends.

### Behavior

- Commands load aggregate → apply → append versioned events → project read models
- Optimistic concurrency on per-aggregate `version`
- `ProjectionReplayService` rebuilds projections from the event stream
- Existing FastAPI routes and desktop UI unchanged (they read projections)

---

## 14. CQRS

Every business FastAPI endpoint dispatches a **Command** (write) or **Query** (read). Controllers never call services directly. Handlers still delegate to the existing Service Layer (no duplicated business logic). See [`CQRS.md`](../CQRS.md).

### Domains Covered

Auth, Categories, Clothing, Outfits, Analytics, Calendar, AI Conversations (including `SendMessageCommand` → `AdelleService`).

### Dispatchers

- `CommandDispatcher` / `QueryDispatcher` with `register` + `execute`
- `cqrs/registration.py` wires all handlers
- DI: `get_command_dispatcher`, `get_query_dispatcher`

> CQRS does **not** alter AI business logic or the outfit engine; `SendMessageCommand` only routes into `AdelleService`.

---

## 15. MVC

Backend MVC mapping:

| MVC Role | Backend Layer | Path |
|----------|--------------|------|
| **Model** | ORM entities + Pydantic schemas | `app/models/`, `app/schemas/` |
| **View** | JSON responses (FastAPI auto-serialization) | Response models in routers |
| **Controller** | API route handlers | `app/api/`, `app/ai/routers/` |

Controllers validate input via Pydantic schemas, call services or CQRS dispatchers, and return serialized responses. No business logic in controllers.

---

## 16. MVP

Desktop MVP mapping:

| MVP Role | Desktop Layer | Path |
|----------|--------------|------|
| **Model** | Data state, DTOs | `modules/*/model.py` |
| **View** | Qt widgets, layouts | `modules/*/view.py` |
| **Presenter** | Logic, API calls | `modules/*/presenter.py` |

Views never call APIs directly. Presenters mediate all communication between views and the backend API client (`desktop/core/api_client.py`).

---

## 17. Repository Pattern

One repository per entity, bound to a SQLAlchemy session:

| Repository | Path | Entity |
|------------|------|--------|
| `UserRepository` | `repositories/user_repository.py` | User |
| `CategoryRepository` | `repositories/category_repository.py` | Category |
| `ClothingItemRepository` | `repositories/clothing_item_repository.py` | ClothingItem |
| `OutfitRepository` | `repositories/outfit_repository.py` | Outfit |
| `ConversationRepository` | `repositories/conversation_repository.py` | AIConversation |
| `CalendarEventRepository` | `repositories/calendar_event_repository.py` | CalendarEvent |
| `EventRepository` | `repositories/event_repository.py` | Event |

Repositories contain only data access logic — no business rules.

---

## 18. Service Layer

Business logic and orchestration:

| Service | Path | Responsibilities |
|---------|------|-----------------|
| `AuthService` | `services/auth_service.py` | Registration, login, password hashing, JWT |
| `ClothingItemService` | `services/clothing_item_service.py` | CRUD, image upload, garment analysis, favorites |
| `OutfitService` | `services/outfit_service.py` | CRUD, outfit item management |
| `CategoryService` | `services/category_service.py` | Category CRUD |
| `CalendarEventService` | `services/calendar_event_service.py` | Event CRUD with outfit linking |
| `ConversationService` | `services/conversation_service.py` | Conversation CRUD |
| `EventStoreService` | `services/event_store_service.py` | Append-only event logging |

Services call repositories and append events via `EventStoreService`.

---

## 19. Dependency Injection

Centralized in `backend/app/core/dependencies.py` (~550 lines):

```mermaid
flowchart TB
    Request --> Controller
    Controller -->|Depends| get_current_user
    Controller -->|Depends| get_command_dispatcher
    Controller -->|Depends| get_adelle_service
    
    get_db --> get_*_repository --> get_*_service --> get_*_dispatcher
    get_ollama_gateway --> get_adelle_service
    get_vector_store --> get_knowledge_retriever --> get_adelle_service
    get_wardrobe_context_builder --> get_adelle_service
```

Singleton caches: `_vector_store`, `_wardrobe_context_cache`, `_wardrobe_index_cache`, `_knowledge_document_ingester`.

---

## 20. Authentication

| Aspect | Implementation |
|--------|---------------|
| Protocol | OAuth2 password flow + JWT bearer |
| Token creation | `backend/app/core/security.py` |
| Token validation | `get_current_user()` dependency |
| Password hashing | passlib (bcrypt) |
| Token expiry | 30 minutes (configurable) |
| Protected routes | All except `/auth/register`, `/auth/login`, `/health` |

Flow: Login → verify credentials → create JWT → client stores token → subsequent requests include `Authorization: Bearer <token>`.

---

## 21. REST API

40 endpoints across 7 routers + health check. Full reference: [`API.md`](../API.md)

| Router | Prefix | Endpoints |
|--------|--------|----------:|
| Health | `/health` | 1 |
| Auth | `/auth` | 7 |
| Categories | `/categories` | 5 |
| Clothing Items | `/clothing-items` | 8 |
| Wardrobe Analytics | `/wardrobe` | 1 |
| Outfits | `/outfits` | 8 |
| Calendar Events | `/calendar-events` | 5 |
| Conversations | `/conversations` | 6 |

All routes prefixed with `/api/v1`. OpenAPI docs at `/docs`.

---

## 22. SQLAlchemy

SQLAlchemy 2.0 with declarative base:

| Aspect | Detail |
|--------|--------|
| Base | `backend/app/database/database.py` |
| Models | 9 entities in `backend/app/models/` |
| Primary keys | UUID everywhere |
| Relationships | Foreign keys with cascade rules |
| Session | `get_db()` yields session per request |

Dialect support: SQLite (dev), SQL Server via pyodbc (prod).

---

## 23. Alembic

9 versioned migrations in `backend/alembic/versions/`:

| # | File | Description |
|---|------|-------------|
| 0001 | `initial_schema.py` | Users, categories, clothing items |
| 0002 | `update_clothing_item_fields.py` | Extended metadata fields |
| 0003 | `categories_and_outfits_crud.py` | Outfits, outfit items |
| 0004 | `ai_message_structured_payload.py` | Structured AI responses |
| 0005 | `clothing_item_fashion_metadata.py` | Garment AI metadata JSON |
| 0006 | `outfit_adele_metadata.py` | Adèle outfit metadata |
| 0007 | `conversation_session_state.py` | Conversation state JSON |
| 0008 | `calendar_events.py` | Calendar events table |
| 0009 | `event_store.py` | Append-only events table |

Run: `cd backend && alembic upgrade head`

---

## 24. Docker

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Ollama service only |

```yaml
# docker-compose.yml services
ollama:   # Ollama on port 11434
```

Volume: `ollama_data`.

Backend and desktop run on the host. The backend connects to Ollama via `OLLAMA_BASE_URL=http://127.0.0.1:11434`.

---

## 25. Ollama

Local LLM runtime for Adèle:

| Setting | Default | Purpose |
|---------|---------|---------|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | API endpoint |
| `OLLAMA_MODEL` | `llama3.2` | Chat model |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | RAG embeddings |
| `OLLAMA_TIMEOUT_SECONDS` | 120 | Request timeout |
| `OLLAMA_NUM_CTX` | 8192 | Context window |

Gateway: `backend/app/ai/gateway/ollama_gateway.py`

With Docker: run `docker compose up`, then the local backend connects to `http://127.0.0.1:11434` via the gateway (unchanged).

---

## 26. QtCharts

Dashboard analytics visualization:

| Component | Path |
|-----------|------|
| Chart widgets | `desktop/modules/dashboard/chart_widgets.py` |
| Analytics data | `desktop/modules/dashboard/analytics.py` |
| Dashboard view | `desktop/modules/dashboard/view.py` |

Chart types: category distribution (pie), season breakdown (bar), color distribution (bar), wardrobe growth (line), outfit history (line).

Data source: GET `/api/v1/wardrobe/analytics` → processed by presenter → rendered by chart widgets.

---

## 27. GitHub

| Item | Detail |
|------|--------|
| Repository | [github.com/estisellam/Assorti](https://github.com/estisellam/Assorti.git) |
| CI workflow | `.github/workflows/ci.yml` |
| Triggers | Push/PR to `main`, `master` |
| Python version | 3.12 |
| Lint | Ruff (`backend/app/cqrs`, `tests/cqrs`) |
| Tests | pytest with `PYTHONPATH=backend:desktop` |
| Excluded tests | Ollama-dependent integration tests |

---

## 28. PIV Methodology

Prompt–Implement–Validate cycle documented in `docs/PIV/`:

| Document | Path | Purpose |
|----------|------|---------|
| PRD | `PIV/PRD.md` | Product requirements (implemented) |
| Implementation Plan | `PIV/ImplementationPlan.md` | Development phases |
| Architecture Review | `PIV/ArchitectureReview.md` | Layer compliance check |
| Testing Strategy | `PIV/TestingStrategy.md` | Test approach and coverage |
| Validation | `PIV/Validation.md` | Feature validation checklist |
| Iteration Log | `PIV/IterationLog.md` | Development iterations |
| AI Review | `PIV/AIReview.md` | AI subsystem review |
| Prompt History | `PIV/PromptHistory.md` | Cursor prompt log |

---

## 29. PRD

Product Requirements Document reflects **implemented** features:

| Feature | Status |
|---------|--------|
| Authentication + profile | ✅ |
| Wardrobe management | ✅ |
| Outfit management | ✅ |
| Adèle AI stylist | ✅ |
| Calendar | ✅ |
| Dashboard analytics | ✅ |
| Event Sourcing | ✅ |

Out of scope: weather-aware recommendations, wear-frequency tracking, mobile client, cloud LLM.

See: `docs/PIV/PRD.md`, `docs/02_PRD.md`

---

## 30. Testing Strategy

| Category | Files | Location |
|----------|------:|----------|
| AI tests | 70+ | `tests/ai/` |
| Desktop tests | 20+ | `tests/desktop/` |
| Service tests | 5+ | `tests/services/` |
| CQRS tests | 2+ | `tests/cqrs/` |
| **Total** | **97** | `tests/` |

### Critical Regression Paths

1. **Outfit engine:** `test_outfit_engine_regression.py`, `test_outfit_building.py`
2. **Refinement:** `test_outfit_refinement.py`, `test_outfit_follow_up.py`
3. **Routing:** `test_intent_detector.py`, `test_adelle_service.py`

Run: `PYTHONPATH=backend:desktop pytest tests/ -q`

---

## 31. Deployment

| Mode | Steps |
|------|-------|
| **Local dev** | `docker compose up` (Ollama) → `alembic upgrade head` → uvicorn → `python desktop/app.py` |
| **Docker** | `docker compose up` (Ollama only) |
| **Production** | Somee SQL Server via `DATABASE_URL`, uvicorn behind reverse proxy |

Full guide: [`DEPLOYMENT.md`](../DEPLOYMENT.md)

---

## 32. Folder Structure

```
Assorti/
├── backend/
│   ├── app/
│   │   ├── ai/                 # 21 AI packages
│   │   ├── api/                # REST controllers (MVC)
│   │   ├── config/             # Settings
│   │   ├── core/               # DI, security, exceptions
│   │   ├── cqrs/               # Commands, queries, handlers, dispatchers
│   │   ├── database/           # Engine, session, seeds
│   │   ├── events/             # Event type constants
│   │   ├── models/             # 9 ORM entities
│   │   ├── queries/            # Read-model queries
│   │   ├── repositories/       # 7 repositories
│   │   ├── schemas/            # Pydantic DTOs
│   │   ├── services/           # 7 domain services
│   │   └── utils/              # Image storage utilities
│   └── alembic/                # 9 migrations
├── desktop/
│   ├── app.py                  # Entry point
│   ├── main_window.py          # Shell + sidebar
│   ├── core/                   # Navigation, session, API client
│   ├── modules/                # 8 MVP feature modules
│   ├── shared/                 # Widgets, theme, locale
│   └── resources/              # Images, icons
├── tests/                      # 97 test files
├── docs/                       # Documentation
├── .github/workflows/          # CI pipeline
├── docker-compose.yml          # Ollama service only
└── requirements.txt
```

---

## 33. Database Schema

### ER Diagram

```mermaid
erDiagram
    User ||--o{ ClothingItem : owns
    User ||--o{ Outfit : creates
    User ||--o{ AIConversation : has
    User ||--o{ CalendarEvent : schedules
    User ||--o{ Event : triggers
    Category ||--o{ ClothingItem : categorizes
    Outfit ||--o{ OutfitItem : contains
    ClothingItem ||--o{ OutfitItem : "used in"
    AIConversation ||--o{ AIMessage : contains
    Outfit ||--o| CalendarEvent : "linked to"

    User {
        uuid id PK
        string email UK
        string display_name
        string password_hash
        string avatar_url
        bool is_active
        datetime created_at
    }
    Category {
        uuid id PK
        string name
        uuid user_id FK
        bool is_system
    }
    ClothingItem {
        uuid id PK
        uuid user_id FK
        uuid category_id FK
        string name
        string color
        string season
        string occasion
        json fashion_metadata
        bool is_favorite
        datetime created_at
    }
    Outfit {
        uuid id PK
        uuid user_id FK
        string name
        string season
        string occasion
        json adele_metadata
        bool is_favorite
    }
    OutfitItem {
        uuid id PK
        uuid outfit_id FK
        uuid clothing_item_id FK
        string slot
    }
    AIConversation {
        uuid id PK
        uuid user_id FK
        string title
        json session_state
    }
    AIMessage {
        uuid id PK
        uuid conversation_id FK
        string role
        text content
        json structured_payload
    }
    CalendarEvent {
        uuid id PK
        uuid user_id FK
        uuid outfit_id FK
        string title
        datetime event_date
    }
    Event {
        uuid id PK
        string aggregate_type
        string aggregate_id
        string event_type
        uuid user_id FK
        json payload
        datetime created_at
    }
```

### Cascade Rules

| Delete | Cascades To |
|--------|-------------|
| User | ClothingItems, Outfits, AIConversations, CalendarEvents |
| ClothingItem | OutfitItems |
| Outfit | OutfitItems |
| AIConversation | AIMessages |

---

## 34. API Endpoints

| # | Method | Path | Auth | Router |
|---|--------|------|:----:|--------|
| 1 | GET | `/health` | No | main.py |
| 2 | POST | `/auth/register` | No | auth |
| 3 | POST | `/auth/login` | No | auth |
| 4 | GET | `/auth/me` | Yes | auth |
| 5 | PUT | `/auth/me` | Yes | auth |
| 6 | PUT | `/auth/me/password` | Yes | auth |
| 7 | POST | `/auth/me/avatar` | Yes | auth |
| 8 | DELETE | `/auth/me/avatar` | Yes | auth |
| 9 | GET | `/categories` | Yes | categories |
| 10 | GET | `/categories/{id}` | Yes | categories |
| 11 | POST | `/categories` | Yes | categories |
| 12 | PUT | `/categories/{id}` | Yes | categories |
| 13 | DELETE | `/categories/{id}` | Yes | categories |
| 14 | GET | `/clothing-items` | Yes | clothing_items |
| 15 | GET | `/clothing-items/{id}` | Yes | clothing_items |
| 16 | POST | `/clothing-items` | Yes | clothing_items |
| 17 | PUT | `/clothing-items/{id}` | Yes | clothing_items |
| 18 | DELETE | `/clothing-items/{id}` | Yes | clothing_items |
| 19 | POST | `/clothing-items/{id}/images` | Yes | clothing_items |
| 20 | PUT | `/clothing-items/{id}/fashion-metadata` | Yes | clothing_items |
| 21 | POST | `/clothing-items/{id}/favorite` | Yes | clothing_items |
| 22 | GET | `/wardrobe/analytics` | Yes | wardrobe_analytics |
| 23 | GET | `/outfits` | Yes | outfits |
| 24 | GET | `/outfits/{id}` | Yes | outfits |
| 25 | POST | `/outfits` | Yes | outfits |
| 26 | PUT | `/outfits/{id}` | Yes | outfits |
| 27 | DELETE | `/outfits/{id}` | Yes | outfits |
| 28 | GET | `/outfits/{id}/items` | Yes | outfits |
| 29 | POST | `/outfits/{id}/items` | Yes | outfits |
| 30 | DELETE | `/outfits/{id}/items/{item_id}` | Yes | outfits |
| 31 | GET | `/calendar-events` | Yes | calendar_events |
| 32 | GET | `/calendar-events/{id}` | Yes | calendar_events |
| 33 | POST | `/calendar-events` | Yes | calendar_events |
| 34 | PATCH | `/calendar-events/{id}` | Yes | calendar_events |
| 35 | DELETE | `/calendar-events/{id}` | Yes | calendar_events |
| 36 | GET | `/conversations` | Yes | conversations |
| 37 | POST | `/conversations` | Yes | conversations |
| 38 | GET | `/conversations/{id}` | Yes | conversations |
| 39 | PATCH | `/conversations/{id}` | Yes | conversations |
| 40 | DELETE | `/conversations/{id}` | Yes | conversations |
| 41 | POST | `/conversations/{id}/messages` | Yes | conversations |

> Note: 40 core REST endpoints + health check. The messages endpoint is the primary AI interaction point.

---

## 35. Desktop Modules

| Module | Path | Model | View | Presenter | QSS |
|--------|------|-------|------|-----------|-----|
| Auth (login) | `modules/auth/` | `model.py` | `view.py` | `presenter.py` | `auth.qss` |
| Auth (register) | `modules/auth/` | `model.py` | `register_view.py` | `register_presenter.py` | `auth.qss` |
| Dashboard | `modules/dashboard/` | `model.py` | `view.py` | `presenter.py` | `dashboard.qss` |
| Wardrobe | `modules/wardrobe/` | `model.py` | `view.py` | `presenter.py` | `wardrobe.qss` |
| Outfits | `modules/outfits/` | `model.py` | `view.py` | `presenter.py` | `outfits.qss` |
| Stylist | `modules/stylist/` | `model.py` | `view.py` | `presenter.py` | `stylist.qss` |
| Calendar | `modules/calendar/` | `model.py` | `view.py` | `presenter.py` | `calendar.qss` |
| Profile | `modules/profile/` | `model.py` | `view.py` | `presenter.py` | `profile.qss` |

Supporting files: `desktop/core/` (navigation, session, API client), `desktop/shared/` (widgets, theme).

---

## 36. Backend Modules

| Module | Path | Files | Purpose |
|--------|------|------:|---------|
| API controllers | `app/api/` | 6 routers | HTTP endpoints |
| AI routers | `app/ai/routers/` | 1 router | Conversation endpoints |
| Services | `app/services/` | 7 | Business logic |
| Repositories | `app/repositories/` | 7 | Data access |
| Models | `app/models/` | 9 | ORM entities |
| Schemas | `app/schemas/` | 8+ | Request/response DTOs |
| CQRS | `app/cqrs/` | 15+ | Commands, queries, handlers |
| Core | `app/core/` | 5+ | DI, security, exceptions |
| Config | `app/config/` | 2 | Settings |
| Events | `app/events/` | 2 | Event type constants |
| Queries | `app/queries/` | 2+ | Read-model queries |
| Utils | `app/utils/` | 2+ | Image storage |

---

## 37. AI Modules

21 packages under `backend/app/ai/`:

| # | Package | Path | Purpose |
|---|---------|------|---------|
| 1 | gateway | `ai/gateway/` | Ollama LLM client |
| 2 | services | `ai/services/` | AdelleService, intent detection, context builder |
| 3 | recommendation | `ai/recommendation/` | Deterministic outfit engine |
| 4 | fashion_intelligence | `ai/fashion_intelligence/` | Outfit evaluators and ranking |
| 5 | fashion_reasoning | `ai/fashion_reasoning/` | LLM reasoning agent |
| 6 | fashion_knowledge | `ai/fashion_knowledge/` | Static knowledge modules |
| 7 | rag | `ai/rag/` | Vector store, embeddings, retriever |
| 8 | persona | `ai/persona/` | Adèle identity and tone |
| 9 | prompts | `ai/prompts/` | Intent-specific templates |
| 10 | preference_learning | `ai/preference_learning/` | Learned user preferences |
| 11 | wardrobe_intelligence | `ai/wardrobe_intelligence/` | Dashboard analytics |
| 12 | wardrobe_index | `ai/wardrobe_index/` | Cached wardrobe for engine |
| 13 | intelligence | `ai/intelligence/` | Color harmony, style scoring |
| 14 | garment_analysis | `ai/garment_analysis/` | Photo metadata extraction |
| 15 | security | `ai/security/` | Prompt injection protection |
| 16 | cache | `ai/cache/` | Wardrobe context caching |
| 17 | schemas | `ai/schemas/` | AI Pydantic models |
| 18 | routers | `ai/routers/` | Conversation REST endpoints |
| 19 | style_knowledge | `ai/style_knowledge/` | Style profile registry |
| 20 | knowledge | `ai/knowledge/` | Knowledge base utilities |
| 21 | (root) | `ai/__init__.py` | Package initialization |

---

## 38. Design Patterns

| Pattern | Layer | Implementation | Benefit |
|---------|-------|---------------|---------|
| **MVP** | Desktop | `modules/*/model.py`, `view.py`, `presenter.py` | Views stay thin |
| **MVC** | Backend | `api/` → `services/` → `models/` | Layer separation |
| **CQRS** | Backend | `cqrs/dispatchers/`, `handlers/` | Read/write separation |
| **Repository** | Backend | `repositories/*.py` | Data access isolation |
| **Service Layer** | Backend | `services/*.py` | Business logic centralization |
| **Gateway** | AI | `ai/gateway/ollama_gateway.py` | LLM provider abstraction |
| **Dependency Injection** | Backend | `core/dependencies.py` | Testable wiring |
| **Event Store** | Backend | `EventStoreService` | Audit trail |
| **Strategy** | AI | Intent-based pipeline dispatch | Extensible routing |
| **Factory** | AI | `build_ollama_gateway()` | Configurable creation |
| **Singleton** | Backend | Cached vector store, wardrobe cache | Shared state |

---

## 39. University Requirements Mapping

Full checklist with evidence: [UNIVERSITY_REQUIREMENTS.md](UNIVERSITY_REQUIREMENTS.md)

| Category | Requirements | Implemented |
|----------|:-----------:|:-----------:|
| Functional (user features) | 15 | 14 ✅, 1 ⚠️ |
| Architecture patterns | 8 | 8 ✅ |
| Non-functional | 10 | 10 ✅ |
| Documentation | 12 | 12 ✅ |
| Out of scope | 3 | 0 (by design) |

---

## 40. Challenges and Design Decisions

| # | Challenge | Options Considered | Decision | Rationale |
|---|-----------|-------------------|----------|-----------|
| 1 | Outfit generation quality | Pure LLM vs deterministic engine | **Deterministic engine** | Reproducible, testable, wardrobe-grounded |
| 2 | AI privacy | Cloud LLM vs local Ollama | **Local Ollama** | No data leaves user's machine |
| 3 | CQRS depth | Partial vs full domain coverage | **Full CQRS on all business domains** | Controllers dispatch only; handlers delegate to services |
| 4 | Event sourcing depth | Full ES vs audit layer | **Full ES for Clothing/Outfit** | Event Store is source of truth; projections power API |
| 5 | Desktop framework | Electron vs PySide6 | **PySide6** | Native performance, QtCharts |
| 6 | Database portability | Single DB vs dual-target | **SQLite + SQL Server** | Easy dev, Somee prod hosting |
| 7 | AI response format | Free text vs structured | **Structured responses** | Outfit cards, diagnostics, validation |
| 8 | Outfit refinement | Regenerate vs modify | **State machine refinement** | Preserves context across turns |
| 9 | RAG storage | External DB vs local JSON | **Local JSON vector store** | Simple, no extra infrastructure |
| 10 | Test strategy | E2E only vs layered tests | **Layered unit + integration** | 97 files, fast CI, critical path regression |

### Key Constraint

> **CQRS routes writes/reads; Event Sourcing owns Clothing/Outfit state.** Neither modifies AI business logic, the deterministic outfit engine, or AdelleService pipeline dispatch.

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-07-29 | Initial complete project documentation (40 sections) |
