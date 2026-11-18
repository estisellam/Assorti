# Assorti — Architecture Guide

| Field | Value |
|-------|-------|
| **Project** | Assorti |
| **Version** | MVP 1.0 |
| **Last Updated** | 2026-07-29 |

> **Related docs:** [Project Overview](PROJECT_OVERVIEW.md) · [Technology Guide](TECHNOLOGY_GUIDE.md) · [Final Documentation](FINAL_PROJECT_DOCUMENTATION.md)

---

## Table of Contents

1. [System Context](#1-system-context)
2. [Desktop MVP Pattern](#2-desktop-mvp-pattern)
3. [Backend MVC Layers](#3-backend-mvc-layers)
4. [CQRS Flow](#4-cqrs-flow)
5. [AI Pipeline](#5-ai-pipeline)
6. [RAG Architecture](#6-rag-architecture)
7. [Event Sourcing](#7-event-sourcing)
8. [Docker Deployment](#8-docker-deployment)
9. [Dependency Injection](#9-dependency-injection)
10. [Sequence Diagrams](#10-sequence-diagrams)

---

## 1. System Context

Assorti is a client–server desktop application. The PySide6 client communicates exclusively via REST/JSON with the FastAPI backend. The backend persists data in a relational database and delegates AI workloads to Ollama through a gateway abstraction.

```mermaid
C4Context
    title Assorti System Context

    Person(user, "Registered User", "Manages wardrobe and chats with Adèle")

    System(assorti, "Assorti", "Desktop wardrobe app with AI stylist")

    System_Ext(ollama, "Ollama", "Local LLM runtime")
    SystemDb(db, "Database", "SQLite (dev) / SQL Server (prod)")

    Rel(user, assorti, "Uses", "PySide6 desktop")
    Rel(assorti, db, "Reads/Writes", "SQLAlchemy ORM")
    Rel(assorti, ollama, "Generates text/embeddings", "HTTP REST")
```

### Component Inventory

| Component | Path | Files |
|-----------|------|------:|
| Desktop client | `desktop/` | 86 Python files |
| Backend application | `backend/app/` | 278 Python files |
| Test suite | `tests/` | 97 test files |
| AI subsystem | `backend/app/ai/` | 21 packages |
| API endpoints | `backend/app/api/`, `backend/app/ai/routers/` | 40 routes |

---

## 2. Desktop MVP Pattern

Each of the 8 screens follows **Model–View–Presenter**. Views contain zero business logic; presenters orchestrate API calls and update view state.

```mermaid
flowchart TB
    subgraph Desktop["desktop/"]
        MW["main_window.py<br/>Sidebar + NavigationManager"]
        
        subgraph Modules["modules/ (8 screens)"]
            Auth["auth/<br/>login + register"]
            Dash["dashboard/<br/>analytics charts"]
            Ward["wardrobe/<br/>item CRUD"]
            Outf["outfits/<br/>outfit CRUD"]
            Styl["stylist/<br/>Adèle chat"]
            Cal["calendar/<br/>events"]
            Prof["profile/<br/>settings"]
        end

        subgraph MVP["Per-module MVP"]
            M["Model<br/>state + DTOs"]
            V["View<br/>widgets + QSS"]
            P["Presenter<br/>API + logic"]
            P --> M
            P --> V
            V -->|user events| P
        end

        Core["core/<br/>navigation, session, api_client"]
        Shared["shared/<br/>widgets, theme, locale"]
    end

    MW --> Modules
    Modules --> Core
    Core -->|HTTP REST| Backend["FastAPI Backend"]
```

### Screen Map

| Route | Module Path | Presenter | Purpose |
|-------|-------------|-----------|---------|
| `login` | `desktop/modules/auth/` | `presenter.py` | JWT authentication |
| `register` | `desktop/modules/auth/` | `register_presenter.py` | User registration |
| `dashboard` | `desktop/modules/dashboard/` | `presenter.py` | Analytics + inspiration |
| `wardrobe` | `desktop/modules/wardrobe/` | `presenter.py` | Clothing management |
| `outfits` | `desktop/modules/outfits/` | `presenter.py` | Outfit management |
| `stylist` | `desktop/modules/stylist/` | `presenter.py` | Adèle conversations |
| `calendar` | `desktop/modules/calendar/` | `presenter.py` | Event scheduling |
| `profile` | `desktop/modules/profile/` | `presenter.py` | Account settings |

Navigation is managed by `NavigationManager` in `desktop/core/navigation.py`.

---

## 3. Backend MVC Layers

The backend follows **MVC** with controllers in `app/api/`, models in `app/models/`, and business logic in `app/services/`.

```mermaid
flowchart TB
    Client["Desktop Client"] -->|REST/JSON| Controllers

    subgraph Backend["backend/app/"]
        Controllers["API Controllers<br/>app/api/<br/>app/ai/routers/"]
        Schemas["Schemas (DTOs)<br/>app/schemas/<br/>app/ai/schemas/"]
        Services["Service Layer<br/>app/services/"]
        Repos["Repository Layer<br/>app/repositories/"]
        Models["ORM Models<br/>app/models/"]
        Core["Core<br/>security, DI, exceptions"]
    end

    Controllers --> Schemas
    Controllers --> Services
    Controllers --> CQRS["CQRS Dispatchers<br/>app/cqrs/"]
    CQRS --> Services
    Services --> Repos
    Repos --> Models
    Models --> DB[("Database")]
    Services --> EventStore["EventStoreService"]
    EventStore --> Repos
    Core -.->|Depends| Controllers
    Core -.->|Depends| Services
```

### Layer Rules

| Layer | May Call | Must Not Call |
|-------|----------|---------------|
| API controllers | Services, CQRS dispatchers, schemas | Repositories directly |
| CQRS handlers | Services only | Repositories, ORM models |
| Services | Repositories, other services, event store | API controllers |
| Repositories | ORM models, SQLAlchemy session | Services, controllers |

---

## 4. CQRS Flow

Every business write goes through a **Command**; every business read through a **Query**. API controllers validate input, dispatch via `CommandDispatcher` / `QueryDispatcher`, and return response schemas. Controllers **never** call services directly. Handlers delegate to existing services — **no business logic is duplicated.** Full catalogue: [`CQRS.md`](../CQRS.md).

```mermaid
flowchart LR
    subgraph WritePath["Write Path (Commands)"]
        API_C["API Controller"]
        CD["CommandDispatcher"]
        CH["Command Handler"]
        Svc["Domain Service"]
        API_C -->|"Command"| CD
        CD --> CH
        CH --> Svc
    end

    subgraph ReadPath["Read Path (Queries)"]
        API_Q["API Controller"]
        QD["QueryDispatcher"]
        QH["Query Handler"]
        ReadSvc["Service / read model"]
        API_Q -->|"Query"| QD
        QD --> QH
        QH --> ReadSvc
    end

    Svc --> Repo["Repository"]
    ReadSvc --> Repo
    Repo --> DB[("Database")]
```

### Domains

Auth · Categories · Clothing · Outfits · Analytics · Calendar · AI Conversations

Registration: `backend/app/cqrs/registration.py`  
Dispatch: `command_dispatcher.py`, `query_dispatcher.py`  
Regression: `tests/cqrs/test_api_cqrs_coverage.py`

Exempt: `GET /api/v1/health` (infrastructure).

---

## 5. AI Pipeline

`AdelleService` orchestrates the full AI pipeline. The outfit engine remains **deterministic and unchanged** — CQRS does not affect AI logic.

```mermaid
flowchart TB
    UserMsg["User Message"] --> API["POST /conversations/{id}/messages"]
    API --> Adelle["AdelleService"]
    
    Adelle --> Safety["Prompt Safety Check"]
    Safety --> Intent["RuleBasedIntentDetector"]
    
    Intent -->|OUTFIT| OutfitPipe["Outfit Pipeline"]
    Intent -->|STYLE_QA| StylePipe["Style Q&A Pipeline"]
    Intent -->|WARDROBE_ANALYSIS| WardPipe["Wardrobe Analysis"]
    Intent -->|SHOPPING| ShopPipe["Shopping Advisor"]
    Intent -->|ITEM_EVAL| EvalPipe["Item Evaluation"]

    subgraph OutfitPipe["Outfit Pipeline (Deterministic)"]
        WCtx["WardrobeContextBuilder"]
        Engine["RuleBasedOutfitCandidateEngine"]
        FI["OutfitFashionIntelligenceEngine"]
        Reason["AdeleFashionReasoningAgent"]
        Resolver["RenderableOutfitResolver"]
        WCtx --> Engine --> FI --> Reason --> Resolver
    end

    subgraph LLMLayer["LLM Layer"]
        RAG["KnowledgeRetriever"]
        Prompt["PromptBuilder"]
        Gateway["OllamaGateway"]
        Validate["ResponseValidator"]
        Enrich["ResponseEnricher"]
        RAG --> Prompt --> Gateway --> Validate --> Enrich
    end

    OutfitPipe --> LLMLayer
    StylePipe --> LLMLayer
    WardPipe --> LLMLayer

    Enrich --> Response["SendMessageResponse<br/>text + outfit cards"]
```

### Key AI Files

| Component | File |
|-----------|------|
| Orchestrator | `backend/app/ai/services/adelle_service.py` |
| Intent detection | `backend/app/ai/services/intent_detector.py` |
| Outfit engine | `backend/app/ai/recommendation/engine.py` |
| Fashion intelligence | `backend/app/ai/fashion_intelligence/engine.py` |
| LLM gateway | `backend/app/ai/gateway/ollama_gateway.py` |
| Conversation API | `backend/app/ai/routers/conversations.py` |

---

## 6. RAG Architecture

Retrieval-Augmented Generation injects fashion knowledge into Adèle's prompts via local vector search.

```mermaid
flowchart LR
    subgraph Ingestion["Document Ingestion"]
        SK["StyleKnowledgeProvider"]
        FK["FashionKnowledgeRegistry"]
        Ingester["KnowledgeDocumentIngester"]
        SK --> Ingester
        FK --> Ingester
    end

    subgraph Storage["Vector Storage"]
        Embed["OllamaEmbeddingService<br/>nomic-embed-text"]
        VS["LocalVectorStore<br/>rag_vectors.json"]
        Ingester --> Embed --> VS
    end

    subgraph Retrieval["Query Time"]
        Query["User Intent + Message"]
        Retriever["KnowledgeRetriever"]
        TopK["Top-K Chunks"]
        Query --> Retriever
        Retriever --> Embed
        Retriever --> VS
        Retriever --> TopK
    end

    TopK --> Prompt["PromptBuilder"]
    Prompt --> LLM["OllamaGateway"]
```

Configuration in `backend/app/config/settings.py`:
- `rag_top_k`: 5 (general)
- `rag_top_k_outfit`: 2 (outfit-specific)
- `rag_vector_store_path`: `./database/rag_vectors.json`

---

## 7. Event Sourcing

The Event Store is the **source of truth** for ClothingItem and Outfit. Commands append versioned events; relational tables are **projections** that power the existing API and UI.

```mermaid
flowchart TB
    Cmd["Command<br/>(service / CQRS)"] --> Agg["Aggregate<br/>ClothingItem / Outfit"]
    Agg -->|"append events"| Store[("Event Store<br/>versioned, append-only")]
    Store -->|"project"| Proj["Projections<br/>clothing_items / outfits"]
    Store -->|"replay"| Rebuild["ProjectionReplayService"]
    Rebuild --> Proj
    Proj --> API["Queries / API / UI"]

    subgraph EventTypes["Domain Events"]
        E1["ClothingCreated / Updated / Favorited / Deleted"]
        E2["OutfitCreated / Updated / Deleted"]
        E3["OutfitItemAdded / Removed"]
    end

    Store --- EventTypes
```

- Model: `backend/app/models/event.py` (version + metadata)
- Aggregates: `backend/app/events/clothing_aggregate.py`, `outfit_aggregate.py`
- Projections / replay: `backend/app/events/projections.py`, `replay.py`
- Migrations: `0009_event_store.py`, `0010_event_store_versioning.py`
- Optimistic concurrency rejects stale versions (`ConcurrencyConflictError`)
- Auth still uses fail-soft audit append into the same store
- Full design: [`EVENT_SOURCING.md`](../EVENT_SOURCING.md)

---

## 8. Docker Deployment

Only **Ollama** runs in Docker. The FastAPI backend and PySide6 desktop run on the host machine.

```mermaid
flowchart TB
    subgraph Host["Host machine"]
        Desktop["PySide6 Desktop"]
        FastAPI["FastAPI :8000<br/>(uvicorn)"]
        Desktop -->|"API_BASE_URL"| FastAPI
        FastAPI -->|"OLLAMA_BASE_URL<br/>http://127.0.0.1:11434"| OllamaPort["localhost:11434"]
    end

    subgraph DockerCompose["docker-compose.yml"]
        subgraph OllamaSvc["ollama (assorti-ollama)"]
            Ollama["Ollama :11434<br/>llama3.2 + nomic-embed-text"]
        end
        Vol3[("ollama_data")]
    end

    OllamaPort --> Ollama
    Ollama --> Vol3
```

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Ollama service only |
| `.env.example` | `OLLAMA_BASE_URL=http://127.0.0.1:11434` for host → container |

Production database (Somee SQL Server) is configured via `DATABASE_URL` environment variable.

---

## 9. Dependency Injection

All wiring is centralized in `backend/app/core/dependencies.py` using FastAPI `Depends()`.

```mermaid
flowchart TB
    Request["HTTP Request"] --> Controller["API Controller"]

    Controller -->|Depends| CurrentUser["get_current_user()"]
    Controller -->|Depends| Dispatcher["get_command_dispatcher()<br/>get_query_dispatcher()"]
    Controller -->|Depends| Adelle["get_adelle_service()"]

    subgraph DIChain["Dependency Chain"]
        DB["get_db() → Session"]
        Repo["get_*_repository()"]
        Svc["get_*_service()"]
        DB --> Repo --> Svc
    end

    subgraph AIChain["AI Dependency Chain"]
        Ollama["get_ollama_gateway()"]
        Embed["get_ollama_embedding_service()"]
        VS["get_vector_store()"]
        Retriever["get_knowledge_retriever()"]
        WCtx["get_wardrobe_context_builder()"]
        Ollama --> Adelle
        Embed --> Retriever --> Adelle
        WCtx --> Adelle
    end

    Dispatcher --> DIChain
    Adelle --> DIChain
```

Singleton caches: `_vector_store`, `_wardrobe_context_cache`, `_wardrobe_index_cache`, `_knowledge_document_ingester`.

---

## 10. Sequence Diagrams

### 10.1 Login Flow

```mermaid
sequenceDiagram
    actor User
    participant View as AuthView
    participant Presenter as AuthPresenter
    participant API as ApiClient
    participant Backend as POST /auth/login
    participant AuthSvc as AuthService
    participant Repo as UserRepository
    participant DB as Database

    User->>View: Enter email + password
    View->>Presenter: submit_login(credentials)
    Presenter->>API: POST /auth/login
    API->>Backend: JSON body
    Backend->>AuthSvc: authenticate(email, password)
    AuthSvc->>Repo: get_by_email(email)
    Repo->>DB: SELECT user
    DB-->>Repo: User row
    AuthSvc->>AuthSvc: verify_password + create JWT
    AuthSvc-->>Backend: access_token
    Backend-->>API: 200 {access_token}
    API-->>Presenter: token
    Presenter->>Presenter: store session token
    Presenter->>View: navigate to dashboard
```

### 10.2 Outfit Generation Flow

```mermaid
sequenceDiagram
    actor User
    participant View as StylistView
    participant API as POST /conversations/{id}/messages
    participant Adelle as AdelleService
    participant Intent as IntentDetector
    participant WCtx as WardrobeContextBuilder
    participant Engine as RuleBasedOutfitCandidateEngine
    participant FI as OutfitFashionIntelligenceEngine
    participant LLM as OllamaGateway
    participant Repo as ConversationRepository

    User->>View: "Suggest an outfit for dinner"
    View->>API: SendMessageRequest
    API->>Adelle: handle_message(user, request)
    Adelle->>Intent: detect(message)
    Intent-->>Adelle: OUTFIT intent
    Adelle->>WCtx: build(user_id)
    WCtx-->>Adelle: WardrobeContext
    Adelle->>Engine: generate_candidates(context, constraints)
    Engine-->>Adelle: OutfitCandidate[]
    Adelle->>FI: evaluate_and_rank(candidates)
    FI-->>Adelle: ranked outfit
    Adelle->>LLM: generate explanation prompt
    LLM-->>Adelle: caption text
    Adelle->>Repo: save messages + structured payload
    Adelle-->>API: SendMessageResponse (text + outfit cards)
    API-->>View: render outfit cards
```

### 10.3 AI Conversation Flow

```mermaid
sequenceDiagram
    actor User
    participant API as POST /conversations/{id}/messages
    participant Adelle as AdelleService
    participant Safety as PromptSafety
    participant Intent as IntentDetector
    participant RAG as KnowledgeRetriever
    participant Prompt as PromptBuilder
    participant LLM as OllamaGateway
    participant Validator as ResponseValidator
    participant Enricher as ResponseEnricher

    User->>API: "What colors go with navy?"
    API->>Adelle: handle_message()
    Adelle->>Safety: is_prompt_injection_attempt()
    Safety-->>Adelle: safe
    Adelle->>Intent: detect(message)
    Intent-->>Adelle: STYLE_QA intent
    Adelle->>RAG: retrieve(query, top_k=5)
    RAG-->>Adelle: knowledge chunks
    Adelle->>Prompt: build(intent, context, chunks)
    Prompt-->>Adelle: LLM messages
    Adelle->>LLM: complete(messages)
    LLM-->>Adelle: raw response
    Adelle->>Validator: validate(response, context)
    Validator-->>Adelle: ValidationResult
    Adelle->>Enricher: enrich(response, wardrobe)
    Enricher-->>Adelle: AdelleStructuredResponse
    Adelle-->>API: SendMessageResponse
```

---

## Entity Relationship Diagram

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

    User {
        uuid id PK
        string email
        string display_name
        string password_hash
        bool is_active
    }
    Category {
        uuid id PK
        string name
        bool is_system
    }
    ClothingItem {
        uuid id PK
        uuid user_id FK
        uuid category_id FK
        string name
        string color
        json fashion_metadata
        bool is_favorite
    }
    Outfit {
        uuid id PK
        uuid user_id FK
        string name
        json adele_metadata
    }
    OutfitItem {
        uuid id PK
        uuid outfit_id FK
        uuid clothing_item_id FK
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
        datetime event_date
        string title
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

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-07-29 | Initial architecture guide with mermaid diagrams |
