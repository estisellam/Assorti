# Assorti — Project Overview

| Field | Value |
|-------|-------|
| **Product** | Assorti (Assorté) |
| **Slogan** | Style. Organize. Inspire. |
| **Repository** | [github.com/estisellam/Assorti](https://github.com/estisellam/Assorti.git) |
| **Version** | MVP 1.0 |
| **Status** | Implemented and validated |
| **Last Updated** | 2026-07-29 |

---

## Executive Summary

Assorti is an AI-powered desktop wardrobe management application that helps users **organize** their clothing, **compose** outfits, and receive personalized styling guidance from **Adèle** — an intelligent fashion assistant powered by a local LLM (Ollama). The system follows a client–server architecture: a **PySide6 MVP desktop client** communicates with a **FastAPI backend** over REST, with business logic isolated in services, data access in repositories, and AI orchestration in a dedicated 21-package subsystem under `backend/app/ai/`.

The project demonstrates professional software engineering across the full lifecycle: requirements analysis, layered architecture, database design, CQRS structural separation, Event Sourcing for ClothingItem and Outfit aggregates, comprehensive testing (97 test files), Docker containerization, and CI via GitHub Actions.

> **Related docs:** [Technology Guide](TECHNOLOGY_GUIDE.md) · [Architecture Guide](ARCHITECTURE_GUIDE.md) · [Final Documentation](FINAL_PROJECT_DOCUMENTATION.md) · [University Requirements](UNIVERSITY_REQUIREMENTS.md)

---

## Vision and Mission

**Vision:** Transform how people relate to their wardrobe — making getting dressed a creative, confident act rather than a daily source of stress.

**Mission:** Deliver a luxury-grade, privacy-respecting wardrobe management experience that combines elegant digital organization with AI-powered styling guidance, all from a single native desktop application.

---

## Project Goals

| Goal | Status | Evidence |
|------|--------|----------|
| Production-quality desktop application | ✅ | 8 MVP modules in `desktop/modules/` |
| Scalable, maintainable backend architecture | ✅ | api → services → repositories; CQRS dispatchers |
| Local AI fashion assistant (Adèle) | ✅ | `AdelleService`, Ollama gateway, RAG |
| Complete wardrobe and outfit management | ✅ | CRUD APIs + desktop screens |
| Full software development lifecycle | ✅ | PIV docs, SRS, tests, CI, deployment |
| Event Sourcing | ✅ | Event Store + aggregates + projections for Clothing/Outfit |
| Database portability | ✅ | SQLite (dev), SQL Server / Somee (prod) |

---

## Target Users

| User Segment | Profile | Primary Needs |
|--------------|---------|---------------|
| **Style-conscious professionals** (25–45) | 50–200+ items, busy mornings | Quick outfit decisions, organization |
| **Fashion enthusiasts** (18–35) | Trend-aware, experimental | Combination discovery, look documentation |
| **Minimalist wardrobe builders** | Capsule-focused | Visibility, avoid duplication |
| **University evaluators** | Technical reviewers | Architecture, patterns, test coverage |

---

## Implemented Features

### 1. Authentication and Profile
- Register, login, JWT session management
- Profile edit, password change, avatar upload/remove
- Desktop: `desktop/modules/auth/` (login + register screens)

### 2. Wardrobe Management
- Add, edit, delete clothing items with photos
- Category assignment (system + custom), filters, favorites
- Structured fashion metadata for AI analysis
- Desktop: `desktop/modules/wardrobe/`

### 3. Outfit Management
- Create, edit, delete saved outfits from wardrobe items
- Filter by season, occasion, favorites
- Store Adèle-generated outfit metadata
- Desktop: `desktop/modules/outfits/`

### 4. Adèle — AI Stylist
- Persistent multi-turn conversations
- Deterministic outfit recommendations from user's wardrobe
- Wardrobe analysis, shopping advice, item evaluation, style Q&A
- Outfit refinement ("more casual", "swap shoes")
- Desktop: `desktop/modules/stylist/`

### 5. Calendar
- Schedule events with optional linked outfits
- Desktop: `desktop/modules/calendar/`

### 6. Dashboard Analytics
- Wardrobe/outfit counts, category/season/color charts
- Growth trends, favorite breakdown, daily inspiration
- Desktop: `desktop/modules/dashboard/`

### 7. Backend Infrastructure
- 40 REST API endpoints, 9 Alembic migrations
- CQRS command/query dispatchers for all business domains (handlers delegate to services)
- Event Sourcing: versioned Event Store, aggregate replay, projection rebuild
- Docker Compose (Ollama only; backend and desktop run locally)

---

## Project Metrics

| Metric | Count | Location |
|--------|------:|----------|
| Backend Python files | 278 | `backend/app/` |
| Desktop Python files | 86 | `desktop/` |
| Test files | 97 | `tests/` |
| Alembic migrations | 9 | `backend/alembic/versions/` |
| REST API endpoints | 40 | `backend/app/api/`, `backend/app/ai/routers/` |
| AI packages | 21 | `backend/app/ai/` |
| ORM entities | 9 | `backend/app/models/` |
| Desktop screens | 8 | login, register, dashboard, wardrobe, outfits, stylist, calendar, profile |

---

## Architecture at a Glance

```mermaid
flowchart LR
    Desktop["PySide6 Desktop<br/>(MVP)"] -->|REST/JSON| API["FastAPI Controllers<br/>app/api/"]
    API --> CQRS["CQRS Dispatchers<br/>app/cqrs/"]
    CQRS --> Services["Services<br/>app/services/"]
    Services --> Repos["Repositories<br/>app/repositories/"]
    Repos --> DB[("SQLite / SQL Server")]
    API --> AI["AdelleService<br/>app/ai/"]
    AI --> Ollama["Ollama Gateway"]
    AI --> RAG["RAG Vector Store"]
    Services --> Events["EventStoreService"]
    Events --> DB
```

---

## Critical Constraints

These subsystems are **production-critical** and must not regress:

1. **Outfit engine** — deterministic candidate generation, slot completion, scoring (`backend/app/ai/recommendation/`)
2. **Outfit refinement** — multi-turn look modification
3. **Conversation routing** — intent detection and pipeline dispatch in `AdelleService`

> CQRS routes writes/reads; Event Sourcing owns Clothing/Outfit state. Neither alters AI business logic or the deterministic outfit engine.

---

## Documentation Map

| Document | Purpose |
|----------|---------|
| [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) | This file — executive summary |
| [TECHNOLOGY_GUIDE.md](TECHNOLOGY_GUIDE.md) | Full stack with rationale |
| [ARCHITECTURE_GUIDE.md](ARCHITECTURE_GUIDE.md) | Diagrams and layer boundaries |
| [PROJECT_PRESENTATION.md](PROJECT_PRESENTATION.md) | University defense outline |
| [FINAL_PROJECT_DOCUMENTATION.md](FINAL_PROJECT_DOCUMENTATION.md) | Complete 40-section reference |
| [UNIVERSITY_REQUIREMENTS.md](UNIVERSITY_REQUIREMENTS.md) | Requirement checklist with evidence |

**Root-level references:** [`README.md`](../README.md), [`API.md`](../API.md), [`DATABASE.md`](../DATABASE.md), [`ARCHITECTURE.md`](../ARCHITECTURE.md), [`AI_ARCHITECTURE.md`](../AI_ARCHITECTURE.md)

**PIV methodology:** [`docs/PIV/`](PIV/)

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-07-29 | Initial examiner-ready project overview |
