# Assorti — University Defense Presentation

| Field | Value |
|-------|-------|
| **Duration** | 15–20 minutes |
| **Format** | Slides + live demo + Q&A |
| **Audience** | University examiners |
| **Last Updated** | 2026-07-29 |

> **Related docs:** [Project Overview](PROJECT_OVERVIEW.md) · [Architecture Guide](ARCHITECTURE_GUIDE.md) · [Final Documentation](FINAL_PROJECT_DOCUMENTATION.md) · [University Requirements](UNIVERSITY_REQUIREMENTS.md)

---

## Presentation Outline

| # | Section | Time | Slides |
|---|---------|------|--------|
| 1 | Introduction and Problem Statement | 2 min | 1–3 |
| 2 | Project Goals and Scope | 1 min | 4 |
| 3 | Technology Stack | 2 min | 5–6 |
| 4 | System Architecture | 3 min | 7–10 |
| 5 | AI and Adèle Pipeline | 3 min | 11–13 |
| 6 | Design Patterns | 2 min | 14 |
| 7 | Database and API | 1 min | 15 |
| 8 | Testing and CI | 1 min | 16 |
| 9 | Live Demo | 4 min | — |
| 10 | Challenges and Decisions | 2 min | 17 |
| 11 | Conclusion and Q&A | 3 min | 18 |

---

## Slide-by-Slide Guide with Speaker Notes

### Slide 1 — Title

**Content:**
- Assorti — Style. Organize. Inspire.
- AI-Powered Desktop Wardrobe Management
- [Your Name], [University], 2026

**Speaker notes:**
> Good morning/afternoon. Today I present Assorti, a desktop application that combines wardrobe organization with an AI fashion assistant named Adèle. The project demonstrates full-stack software engineering with clean architecture, CQRS, event sourcing, and local AI integration.

---

### Slide 2 — Problem Statement

**Content:**
- People own 50–200+ clothing items but lack visibility
- Daily outfit decisions cause stress and wasted time
- Existing apps focus on shopping, not personal wardrobe intelligence
- Cloud AI raises privacy concerns for personal fashion data

**Speaker notes:**
> The core problem is wardrobe opacity — people forget what they own and repeat the same combinations. Existing solutions either push e-commerce or send personal data to cloud LLMs. Assorti solves both: organize what you own, get AI advice grounded in your actual wardrobe, with all AI running locally via Ollama.

---

### Slide 3 — Solution Overview

**Content:**
- Native desktop app (PySide6) with 8 feature screens
- FastAPI backend with 40 REST endpoints
- Adèle AI stylist: outfit generation, analysis, style Q&A
- Local LLM — no cloud dependency

**Speaker notes:**
> Assorti is a client–server desktop application. The user interacts through a native PySide6 interface with eight screens. The FastAPI backend exposes 40 REST endpoints. Adèle, our AI stylist, runs entirely on local Ollama — the user's wardrobe data never leaves their machine.

---

### Slide 4 — Project Goals

**Content:**

| Goal | Status |
|------|--------|
| Production-quality desktop app | ✅ 8 MVP modules |
| Maintainable backend architecture | ✅ MVC + CQRS + DI |
| Local AI stylist | ✅ Ollama + RAG |
| Full SDLC documentation | ✅ PIV methodology |
| Comprehensive testing | ✅ 97 test files |

**Speaker notes:**
> All five primary goals are met. The codebase contains 278 backend files, 86 desktop files, and 97 test files. Documentation follows the PIV methodology with requirements, architecture review, and validation artifacts.

---

### Slide 5 — Technology Stack (Desktop + Backend)

**Content:**

| Layer | Technology | Why |
|-------|------------|-----|
| Desktop | PySide6, QtCharts | Native UI, professional charts |
| Backend | FastAPI, SQLAlchemy 2.0 | Type-safe REST, ORM abstraction |
| Database | SQLite (dev), SQL Server (prod) | Zero-config dev, Somee hosting |
| AI | Ollama (llama3.2) | Privacy, local inference |
| DevOps | Docker, GitHub Actions CI | Reproducible deployment |

**Speaker notes:**
> Technology choices prioritize privacy, testability, and maintainability. PySide6 gives us native desktop performance without Electron overhead. FastAPI provides automatic OpenAPI documentation and dependency injection. Ollama keeps AI local — no API keys, no data leakage.

---

### Slide 6 — Codebase Metrics

**Content:**

| Metric | Count |
|--------|------:|
| Backend Python files | 278 |
| Desktop Python files | 86 |
| Test files | 97 |
| API endpoints | 40 |
| AI packages | 21 |
| Alembic migrations | 9 |

**Speaker notes:**
> These numbers reflect a substantial, production-oriented codebase — not a prototype. The AI subsystem alone spans 21 packages with dedicated test coverage for the outfit engine, intent detection, and RAG pipeline.

---

### Slide 7 — System Architecture (Context Diagram)

**Content:** Show system context diagram from [Architecture Guide](ARCHITECTURE_GUIDE.md#1-system-context)

**Speaker notes:**
> At the highest level, Assorti has three external dependencies: the user, a relational database, and Ollama for AI. The desktop client communicates exclusively via REST. There is no direct database access from the client — all data flows through the backend API.

---

### Slide 8 — Desktop MVP Architecture

**Content:** Show desktop MVP diagram from [Architecture Guide](ARCHITECTURE_GUIDE.md#2-desktop-mvp-pattern)

**Speaker notes:**
> The desktop follows Model–View–Presenter strictly. Each of the eight screens has its own model, view, and presenter. Views contain zero business logic — they only render widgets and capture input. Presenters handle API calls and state management. This separation makes each module independently testable.

---

### Slide 9 — Backend MVC + CQRS

**Content:** Show backend MVC diagram from [Architecture Guide](ARCHITECTURE_GUIDE.md#3-backend-mvc-layers)

**Speaker notes:**
> The backend uses MVC with controllers in the API layer. Every business write is a Command and every read is a Query. Dispatchers route to handlers that delegate to services — no duplicated business logic. Routes, DTOs, and the AI pipeline stay the same.

---

### Slide 10 — Event Sourcing

**Content:** Show event sourcing diagram from [Architecture Guide](ARCHITECTURE_GUIDE.md#7-event-sourcing)

**Speaker notes:**
> Clothing items and outfits are event-sourced. Commands append versioned events to an append-only Event Store; SQL tables are projections that keep the existing API and UI working. We can replay the store to rebuild read models, and concurrent writers with stale versions are rejected.

---

### Slide 11 — AI Pipeline Overview

**Content:** Show AI pipeline diagram from [Architecture Guide](ARCHITECTURE_GUIDE.md#5-ai-pipeline)

**Speaker notes:**
> AdelleService is the AI orchestrator. When a user sends a message, the pipeline first checks for prompt injection, then detects intent using rule-based classification. For outfit requests, a deterministic engine generates candidates from the user's actual wardrobe items, scores them with fashion intelligence evaluators, and optionally uses the LLM for natural language explanation. This hybrid approach ensures reproducible, testable outfit generation.

---

### Slide 12 — RAG (Retrieval-Augmented Generation)

**Content:** Show RAG diagram from [Architecture Guide](ARCHITECTURE_GUIDE.md#6-rag-architecture)

**Speaker notes:**
> RAG enriches Adèle's responses with fashion knowledge. Static knowledge documents are embedded using Ollama's nomic-embed-text model and stored in a local vector store. At query time, the retriever finds the top-K relevant chunks and injects them into the prompt. This grounds the LLM's responses in curated fashion theory rather than hallucinated advice.

---

### Slide 13 — Outfit Engine (Deterministic)

**Content:**
- Rule-based candidate generation from wardrobe slots
- Fashion intelligence evaluators (color, occasion, versatility)
- No LLM in selection — fully deterministic and testable
- LLM used only for natural language explanation

**Speaker notes:**
> A key design decision: outfit selection is deterministic, not LLM-generated. The engine fills outfit slots (top, bottom, shoes, etc.) from the user's wardrobe using rules and scoring. This means the same wardrobe and constraints always produce the same candidates — making regression testing possible. The LLM only generates the conversational explanation.

---

### Slide 14 — Design Patterns Used

**Content:**

| Pattern | Where | Purpose |
|---------|-------|---------|
| MVP | Desktop modules | UI/logic separation |
| MVC | Backend API layer | Controller/model/view |
| CQRS | `app/cqrs/` | Read/write path separation |
| Repository | `app/repositories/` | Data access abstraction |
| Service Layer | `app/services/` | Business logic |
| Gateway | `app/ai/gateway/` | Ollama abstraction |
| Dependency Injection | `app/core/dependencies.py` | Component wiring |
| Event Store | `EventStoreService` | Audit trail |

**Speaker notes:**
> Eight design patterns are applied consistently. Each serves a specific purpose — MVP keeps views thin, repositories isolate SQL, the gateway pattern lets us swap Ollama for another LLM provider without changing business logic.

---

### Slide 15 — Database and API

**Content:**
- 9 ORM entities, 9 Alembic migrations
- ER diagram (User → ClothingItem → Outfit → OutfitItem)
- 40 REST endpoints across 7 routers
- JWT authentication on all protected routes

**Speaker notes:**
> The database schema supports the full MVP feature set. UUID primary keys throughout. The API follows REST conventions with consistent error handling via global exception handlers. Full endpoint reference is in API.md.

---

### Slide 16 — Testing and CI

**Content:**
- 97 test files covering AI, desktop, services, CQRS
- GitHub Actions: Ruff lint + pytest on every push
- Critical regression suites for outfit engine, refinement, routing
- PIV validation checklist completed

**Speaker notes:**
> Testing is a first-class concern. The AI subsystem alone has 70+ test files. Three critical paths — outfit engine, refinement, and conversation routing — have dedicated regression suites that must pass before any release. CI runs automatically on GitHub.

---

### Slide 17 — Challenges and Key Decisions

**Content:**

| Challenge | Decision | Rationale |
|-----------|----------|-----------|
| LLM outfit quality | Deterministic engine + LLM explanation | Testable, wardrobe-grounded |
| AI privacy | Local Ollama, not cloud API | User data stays local |
| CQRS scope | Structural routing only | Avoid logic duplication |
| Event sourcing depth | Audit layer, not full ES | Pragmatic, non-blocking |
| Database portability | SQLAlchemy dialect abstraction | SQLite dev, SQL Server prod |

**Speaker notes:**
> These five decisions shaped the architecture. The most impactful was choosing a deterministic outfit engine over pure LLM generation — it made the core feature testable and reliable. CQRS and event sourcing were added as structural improvements without touching AI business logic.

---

### Slide 18 — Conclusion

**Content:**
- Assorti delivers a complete wardrobe management + AI styling experience
- 278 backend + 86 desktop + 97 test files
- 8 design patterns, 21 AI packages, 40 API endpoints
- Local AI, full documentation, CI pipeline
- Repository: github.com/estisellam/Assorti

**Speaker notes:**
> In conclusion, Assorti demonstrates professional full-stack development with clean architecture, comprehensive testing, and local AI integration. The project covers the complete software development lifecycle from requirements through deployment. I'm ready for your questions.

---

## Live Demo Flow (4 minutes)

### Pre-Demo Checklist

- [ ] Ollama running with `llama3.2` and `nomic-embed-text` pulled
- [ ] Backend running: `uvicorn app.main:app` from `backend/`
- [ ] Desktop running: `python desktop/app.py`
- [ ] Test user registered with 5+ clothing items in different categories

### Demo Script

| Step | Action | What to Show | Time |
|------|--------|-------------|------|
| 1 | Login | JWT auth, navigate to dashboard | 30s |
| 2 | Dashboard | Category/season charts, item counts | 30s |
| 3 | Wardrobe | Browse items, show filters and favorites | 30s |
| 4 | Adèle chat | "Suggest a casual outfit for brunch" | 60s |
| 5 | Refinement | "Make it more bold" or "swap the shoes" | 30s |
| 6 | Save outfit | Save Adèle's suggestion, view in Outfits | 30s |
| 7 | Calendar | Create event linked to saved outfit | 30s |

**Speaker notes during demo:**
> I'll now demonstrate the core user journey. First, login — the desktop stores a JWT token and navigates to the dashboard. The charts show wardrobe composition by category and season. In the wardrobe module, items can be filtered and favorited. Now the key feature — I'll ask Adèle for outfit advice. Notice the structured response with outfit cards showing actual wardrobe items. I can refine the look conversationally. Finally, I'll save the outfit and schedule it on the calendar.

### Fallback Plan

If Ollama is unavailable:
- Show pre-recorded screenshots of Adèle responses
- Run pytest on outfit engine tests live: `pytest tests/ai/test_outfit_engine_regression.py -v`
- Show Swagger UI at `http://127.0.0.1:8000/docs`

---

## Q&A Preparation

### Architecture Questions

**Q: Why MVP on desktop but MVC on backend?**
> MVP is ideal for desktop UI where views must stay completely passive — presenters handle all logic and API calls. MVC fits the backend because FastAPI routers act as controllers, ORM models are the model layer, and JSON responses are the view. Both enforce separation of concerns.

**Q: Is CQRS fully implemented or just structural?**
> Fully applied to every business domain. Controllers never call services; they dispatch Commands/Queries. Handlers still delegate to services so business logic is not duplicated. Health checks stay outside CQRS as infrastructure.

**Q: Why Event Sourcing instead of only audit logging?**
> The university requires real Event Sourcing. The Event Store is the source of truth for clothing and outfits; projections keep the API stable, and replay can rebuild read models from history.

### AI Questions

**Q: Why deterministic outfit engine instead of pure LLM?**
> Three reasons: (1) reproducibility — same wardrobe produces same candidates, enabling regression tests; (2) grounding — outfits use only items the user actually owns; (3) reliability — no LLM hallucination of non-existent garments.

**Q: How does RAG improve responses?**
> Fashion knowledge documents (color theory, dress codes, style theory) are embedded and stored locally. At query time, the retriever finds relevant chunks and injects them into the LLM prompt, grounding responses in curated knowledge rather than model training data.

**Q: What happens if Ollama is down?**
> The gateway raises a connection error. AdelleService catches this and returns graceful failure messages via the persona layer. The desktop has response recovery UI that shows a friendly error and retry option. Core wardrobe/outfit CRUD works without AI.

### Database Questions

**Q: Why SQLite for dev and SQL Server for production?**
> SQLite requires zero configuration for local development. Production uses SQL Server on Somee hosting, configured via `DATABASE_URL`. SQLAlchemy's dialect abstraction means the same ORM models work on both without code changes.

**Q: How are migrations managed?**
> Alembic with 9 versioned migrations in `backend/alembic/versions/`. Migrations run automatically via the Docker entrypoint script or manually with `alembic upgrade head`.

### Testing Questions

**Q: How do you test AI without Ollama in CI?**
> CI excludes Ollama-dependent integration tests (`test_ollama_gateway.py`, `test_rag_pipeline.py`). The outfit engine, intent detector, and all deterministic AI components have unit tests that run without LLM. 97 test files total.

**Q: What are the critical regression paths?**
> Three: (1) outfit engine candidate generation and scoring, (2) outfit refinement follow-ups, (3) conversation intent routing. Each has dedicated test files run before release.

### Security Questions

**Q: How is authentication handled?**
> JWT bearer tokens via `python-jose`. Passwords hashed with `passlib`. OAuth2 password flow. Token expiry configurable (default 30 minutes). All data endpoints require authentication except register/login.

**Q: Prompt injection protection?**
> `app/ai/security/prompt_safety.py` checks for injection attempts before processing. Detected attempts receive a safe refusal message without reaching the LLM.

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-07-29 | Initial defense presentation outline |
