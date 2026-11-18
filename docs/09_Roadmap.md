# Roadmap

## Document Information

| Field | Value |
|-------|-------|
| Project Name | Assorti |
| Version | 1.0 |
| Status | Planning |
| Last Updated | 2026-07-25 |

---

## Overview

Development is organized into 12 two-week sprints, delivering incremental value from project foundation through MVP launch. Each sprint has clear goals, deliverables, and a complexity estimate.

**Complexity Scale:**

| Rating | Meaning |
|--------|---------|
| **S** | Small — 1–3 days, well-defined scope |
| **M** | Medium — 3–5 days, moderate complexity |
| **L** | Large — 5–8 days, significant complexity or integration |
| **XL** | Extra Large — 8–10 days, major feature or architectural work |

---

## Sprint 1: Project Foundation

**Duration:** 2 weeks
**Complexity:** M

### Goals
- Establish project structure, documentation, and development conventions
- Configure development environment and tooling
- Set up version control and CI pipeline skeleton

### Deliverables
- [x] Project folder structure (desktop, backend, docs, assets, tests, scripts)
- [x] Complete planning documentation (01–13)
- [x] Cursor rules file (`.cursor/rules/assorti.mdc`)
- [x] README and `.gitignore`
- [ ] Python project configuration (`pyproject.toml` for backend and desktop)
- [ ] Development environment setup guide in `10_AI_Context.md`
- [ ] Git repository initialized with branch protection rules

---

## Sprint 2: Backend Core Infrastructure

**Duration:** 2 weeks
**Complexity:** L

### Goals
- Bootstrap the FastAPI application with clean architecture skeleton
- Implement database connection, configuration, and dependency injection
- Set up SQLAlchemy models and Alembic migrations

### Deliverables
- [ ] FastAPI application bootstrap (`app/core/`, `app/config/`)
- [ ] Database session factory and connection management (`app/database/`)
- [ ] SQLAlchemy ORM models for all entities (`app/models/`)
- [ ] Alembic migration setup with initial schema migration
- [ ] Pydantic schemas for all entities (`app/schemas/`)
- [ ] Dependency injection container wiring
- [ ] Health check endpoint (`GET /api/v1/health`)
- [ ] Unit tests for config and database layer

---

## Sprint 3: Authentication and User Management

**Duration:** 2 weeks
**Complexity:** L

### Goals
- Implement complete authentication flow (register, login, refresh, logout)
- Build user profile CRUD operations
- Establish JWT middleware and route protection

### Deliverables
- [ ] `AuthService` with bcrypt password hashing and JWT generation
- [ ] `UserRepository` and `UserService`
- [ ] Auth API endpoints (register, login, refresh, logout)
- [ ] User profile endpoints (get, update, change password, delete account)
- [ ] JWT authentication middleware
- [ ] Guest demo data endpoint
- [ ] Unit tests for auth service and integration tests for auth endpoints

---

## Sprint 4: Closet Management (Backend)

**Duration:** 2 weeks
**Complexity:** L

### Goals
- Implement clothing item CRUD with category support
- Build search, filter, and pagination
- Implement photo upload and favorite toggling

### Deliverables
- [ ] Category seeding and `CategoryRepository`
- [ ] `ClothingItemRepository` with search, filter, and pagination
- [ ] `ClothingItemService` with validation rules
- [ ] CQRS commands: create, update, delete clothing item
- [ ] CQRS queries: get closet, search items, get item by ID
- [ ] Clothing item API endpoints (full CRUD + photo upload + favorite)
- [ ] Category list endpoint
- [ ] Unit and integration tests for closet module

---

## Sprint 5: Outfit Management (Backend)

**Duration:** 2 weeks
**Complexity:** M

### Goals
- Implement outfit CRUD with item composition
- Build favorites system
- Implement dashboard statistics aggregation

### Deliverables
- [ ] `OutfitRepository` and `OutfitItemRepository`
- [ ] `OutfitService` with composition validation
- [ ] `FavoriteRepository` and favorite toggling
- [ ] `DashboardService` with aggregate stats
- [ ] CQRS commands: create, update, delete outfit
- [ ] CQRS queries: get outfits, get dashboard stats, get favorites
- [ ] Outfit and favorites API endpoints
- [ ] Dashboard API endpoint
- [ ] Unit and integration tests for outfit and dashboard modules

---

## Sprint 6: Adèle AI Layer (Backend)

**Duration:** 2 weeks
**Complexity:** XL

### Goals
- Implement AI conversation management
- Build LLM gateway for external AI provider integration
- Construct context-aware prompts with closet data

### Deliverables
- [ ] `LLMGateway` with OpenAI-compatible API integration
- [ ] `ConversationRepository` for threads and messages
- [ ] `AdelleService` with prompt construction and context building
- [ ] CQRS commands: create conversation, send message
- [ ] CQRS queries: list conversations, get conversation with messages
- [ ] Conversation API endpoints
- [ ] Adèle system prompt and persona configuration
- [ ] Error handling for AI service unavailability
- [ ] Unit tests for AdelleService (mocked gateway) and integration tests

---

## Sprint 7: Desktop Shell and Navigation

**Duration:** 2 weeks
**Complexity:** L

### Goals
- Bootstrap PySide6 application with MVP architecture
- Implement main window, sidebar navigation, and routing
- Apply design system styles (QSS stylesheets)

### Deliverables
- [ ] Application bootstrap and main window
- [ ] Sidebar navigation component with all menu items
- [ ] View routing system (presenter-driven screen switching)
- [ ] Base View and Base Presenter classes (`shared/`)
- [ ] API client wrapper with token management (`shared/`)
- [ ] QSS stylesheets implementing design system colors, typography, spacing
- [ ] Placeholder views for all screens (empty layout, correct navigation)
- [ ] Window resize behavior (compact/standard/wide breakpoints)

---

## Sprint 8: Desktop Authentication and Dashboard

**Duration:** 2 weeks
**Complexity:** L

### Goals
- Implement guest, registration, and login screens
- Build dashboard with wardrobe statistics and recent activity
- Wire authentication flow end-to-end

### Deliverables
- [ ] Guest Landing view and presenter
- [ ] Registration view and presenter (with validation)
- [ ] Login view and presenter
- [ ] Auth presenter with token storage and auto-refresh
- [ ] Dashboard view and presenter
- [ ] Dashboard stat cards and recent items/outfits widgets
- [ ] Empty state designs for first-time users
- [ ] Error handling and loading states for all auth screens

---

## Sprint 9: Desktop Closet and Outfit Builder

**Duration:** 2 weeks
**Complexity:** XL

### Goals
- Implement full closet management UI (browse, add, edit, delete)
- Build outfit builder with item selection and canvas
- Implement photo upload and favorites

### Deliverables
- [ ] Closet grid view with search, filters, and pagination
- [ ] Clothing Item Card widget
- [ ] Add/Edit Clothing Item form view and presenter
- [ ] Clothing Item Detail view
- [ ] Photo upload with drag-and-drop
- [ ] Outfit list view with Outfit Card widget
- [ ] Outfit Builder view with item picker and canvas
- [ ] Outfit Detail view
- [ ] Favorite toggle on items and outfits
- [ ] Delete confirmation dialogs

---

## Sprint 10: Desktop Adèle, Profile, and Settings

**Duration:** 2 weeks
**Complexity:** L

### Goals
- Implement Adèle chat interface with conversation history
- Build profile and settings screens
- Complete all remaining desktop views

### Deliverables
- [ ] Adèle chat view with message bubbles and typing indicator
- [ ] Conversation history panel
- [ ] AdellePresenter with message sending and history loading
- [ ] Profile view and edit form
- [ ] Settings view with account management tabs
- [ ] Change password dialog
- [ ] Delete account flow with confirmation
- [ ] Logout flow

---

## Sprint 11: Integration, Testing, and Polish

**Duration:** 2 weeks
**Complexity:** L

### Goals
- End-to-end integration testing across all features
- UI polish and design system compliance audit
- Performance optimization and bug fixing

### Deliverables
- [ ] End-to-end test suite covering all user flows
- [ ] UI compliance audit against design system
- [ ] Performance profiling and optimization (startup time, closet rendering)
- [ ] Error handling audit across all screens
- [ ] Accessibility review (keyboard navigation, focus management)
- [ ] Cross-platform testing (macOS, Windows, Linux)
- [ ] Bug fixes from testing phase

---

## Sprint 12: MVP Launch Preparation

**Duration:** 2 weeks
**Complexity:** M

### Goals
- Final QA and regression testing
- Prepare distribution packages
- Complete launch documentation

### Deliverables
- [ ] Full regression test pass
- [ ] Desktop application installer/build for macOS, Windows, Linux
- [ ] Backend deployment guide
- [ ] User onboarding documentation
- [ ] Release notes for v1.0.0
- [ ] MVP launch sign-off

---

## Post-MVP Phases

### Phase 2: Enhanced Intelligence (Sprints 13–16)
- Weather-aware outfit suggestions
- Wardrobe analytics dashboard
- Photo auto-tagging (category/color detection)
- Calendar outfit planning

### Phase 3: Connected Ecosystem (Sprints 17–20)
- Cloud sync and multi-device support
- Shopping gap recommendations
- Lookbook export (PDF, image)
- PostgreSQL production deployment

### Phase 4: Platform Expansion (Sprints 21+)
- Mobile companion app
- Stylist marketplace
- Community and social features

---

## Sprint Summary

| Sprint | Focus | Complexity | Cumulative |
|--------|-------|------------|------------|
| 1 | Project Foundation | M | M |
| 2 | Backend Core Infrastructure | L | L |
| 3 | Authentication and Users | L | L |
| 4 | Closet Management (Backend) | L | L |
| 5 | Outfit Management (Backend) | M | M |
| 6 | Adèle AI Layer (Backend) | XL | XL |
| 7 | Desktop Shell and Navigation | L | L |
| 8 | Desktop Auth and Dashboard | L | L |
| 9 | Desktop Closet and Outfits | XL | XL |
| 10 | Desktop Adèle, Profile, Settings | L | L |
| 11 | Integration and Polish | L | L |
| 12 | MVP Launch Preparation | M | M |

**Total MVP Timeline:** 24 weeks (6 months)

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-07-25 | Assorti Team | Initial roadmap document |
