# Implemented Features

This document lists features that exist in the codebase today. Items marked *planned* in older docs but not implemented are excluded.

---

## Authentication

- User registration and login with JWT tokens
- Profile update, password change, avatar upload/delete
- Desktop auth module with login and registration views
- **Paths:** `backend/app/api/auth.py`, `backend/app/services/auth_service.py`, `desktop/modules/auth/`

---

## Wardrobe (My Closet)

- Clothing item CRUD with image upload
- Category assignment (system + user categories)
- Filters: category, color, season, occasion, favorites
- Sort by newest/oldest/name
- Garment fashion metadata (structured fields for AI)
- Favorite toggle
- **Paths:** `backend/app/api/clothing_items.py`, `backend/app/api/categories.py`, `desktop/modules/wardrobe/`

---

## Outfits

- Outfit CRUD with item composition
- Filters: season, occasion, favorites
- Add/remove items from outfits
- Adèle-generated outfit metadata stored on save
- **Paths:** `backend/app/api/outfits.py`, `desktop/modules/outfits/`

---

## Adèle — AI Stylist

- Multi-turn conversations with persistent history
- Conversation list, create, rename, delete
- Structured JSON responses with outfit cards
- Intent routing: outfit recommendation, wardrobe analysis, shopping, item evaluation, style Q&A
- Quick actions from desktop UI
- Graceful error handling and response recovery
- **Paths:** `backend/app/ai/routers/conversations.py`, `backend/app/ai/services/adelle_service.py`, `desktop/modules/stylist/`

### Outfit Engine (Deterministic)

- Wardrobe index with full-garment coverage (Phase 1)
- Rule-based candidate generation with bucket taxonomy
- Fashion intelligence evaluators (color, occasion, proportion, texture, style theory, season, versatility, user preference)
- Slot engine for outfit completion
- Outfit refinement (bold, casual, swap slot, different look)
- Outfit retry and follow-up state machine
- Wardrobe intelligence and goal-oriented styling (Phase 5)
- Preference learning service
- **Paths:** `backend/app/ai/recommendation/`, `backend/app/ai/fashion_intelligence/`, `backend/app/ai/wardrobe_intelligence/`

### RAG Knowledge Retrieval

- 28 markdown knowledge documents
- Ollama embeddings via `nomic-embed-text`
- Local JSON vector store
- Intent-scoped collection filtering
- **Paths:** `backend/app/ai/rag/`, `backend/app/ai/knowledge/documents/`

---

## Calendar

- Calendar event CRUD (title, date, linked outfit)
- Upcoming events filter
- Desktop calendar module with event dialog
- **Paths:** `backend/app/api/calendar_events.py`, `desktop/modules/calendar/`

---

## Dashboard

- Wardrobe summary cards (item count, outfit count, favorites)
- Category, season, color, and growth charts
- Outfit history chart
- Daily inspiration widget
- **Paths:** `desktop/modules/dashboard/`, `desktop/modules/dashboard/analytics.py`

---

## Profile

- View and edit user profile from desktop
- **Paths:** `desktop/modules/profile/`, `backend/app/api/auth.py` (profile endpoints)

---

## Event Store (Audit)

- Append-only domain events for auth, clothing, outfit, and conversation actions
- Non-blocking: failures are logged, never break callers
- **Paths:** `backend/app/services/event_store_service.py`, `backend/app/models/event.py`

---

## Infrastructure

- FastAPI backend with health check (`GET /api/v1/health`)
- Static file serving for clothing item uploads (`/uploads/`)
- Alembic migrations (9 versions)
- SQLite dev database; SQL Server production support via `DATABASE_URL`
- 95+ test modules, 680+ pytest cases
- **Paths:** `backend/app/main.py`, `backend/alembic/`, `tests/`

---

## Not Yet Implemented

The following appear in planning docs but have no working implementation:

- Weather-aware recommendations
- Wear-frequency tracking
- Docker deployment
- Separate CQRS command/query handlers
- PostgreSQL (SQL Server is the production target in settings)
