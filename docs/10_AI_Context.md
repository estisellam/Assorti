# AI Context

## Document Information

| Field | Value |
|-------|-------|
| Project Name | Assorti |
| Slogan | Style. Organize. Inspire. |
| Version | 1.0 |
| Status | Planning |
| Purpose | Permanent context for AI coding assistants |
| Last Updated | 2026-07-25 |

---

## Purpose of This Document

This document is the **single source of truth** for any AI coding assistant working on the Assorti project. Read this file first before writing any code. It defines the project vision, architecture rules, coding standards, naming conventions, and workflow expectations.

If anything in this document conflicts with a user instruction, the user instruction takes precedence. If anything conflicts with other documentation, this file takes precedence for coding decisions.

---

## Project Vision

Assorti is a **luxury desktop wardrobe management application** with an integrated AI style assistant named **Adèle**. The product helps users style their look, organize their closet, and find fashion inspiration.

**Tech stack:**
- **Desktop:** Python 3.11+, PySide6, MVP architecture
- **Backend:** Python 3.11+, FastAPI, clean architecture with CQRS
- **Database:** SQLite (dev) / PostgreSQL (prod), SQLAlchemy ORM
- **AI:** OpenAI-compatible LLM API via gateway pattern

**What we are building (MVP):**
- Guest mode, registration, login
- Digital closet (CRUD, search, filter, favorites)
- Outfit builder (compose, save, manage outfits)
- Adèle AI chat (conversational style assistant)
- Dashboard (stats, recent activity)
- Profile and settings

**What we are NOT building (MVP):**
- Mobile apps, e-commerce, social features, cloud sync, weather integration, photo auto-tagging

---

## Coding Standards

### Language and Runtime
- **Python 3.11+** for all application code (backend and desktop)
- **English only** for all identifiers: file names, class names, function names, variable names, comments, docstrings, and documentation
- **Type hints required** on all function signatures, method parameters, and return types
- **No `Any` type** unless absolutely unavoidable — use specific types or `TypeAlias`

### Code Quality
- Follow **SOLID** principles
- One responsibility per file and per class
- Keep files focused and reasonably small (target: under 200 lines; split if exceeding 300)
- Prefer composition over inheritance
- Use dataclasses for data structures (desktop models, DTOs)
- Use Pydantic models for API request/response validation (backend schemas)
- No magic numbers — use named constants
- No commented-out code in commits

### Formatting
- **Formatter:** `black` (line length 88)
- **Import sorting:** `isort`
- **Linting:** `ruff`
- **Type checking:** `mypy` (strict mode)

### Error Handling
- Backend: Raise domain-specific exceptions in services; catch and translate in API layer
- Desktop: Presenters catch API errors and display user-friendly messages via views
- Never swallow exceptions silently
- Never expose internal error details to the user

### Testing
- **Framework:** pytest + pytest-asyncio
- **Coverage target:** 80%+ for services and repositories
- **Naming:** `test_{method}_{scenario}_{expected_result}`
- **Structure:** Arrange-Act-Assert pattern
- Mock external dependencies (LLM gateway, database in unit tests)

---

## Architecture Rules

### Non-Negotiable Rules

1. **Never place business logic inside Views** — Views render UI and capture input only
2. **Never modify the architecture** (folder structure, layer boundaries) without explicit user approval
3. **Update documentation** in `docs/` whenever architecture changes
4. **Backend layers must not skip levels** — API → Service → Repository → Database (never API → Repository directly)
5. **Desktop views must not call the API directly** — always go through the presenter
6. **External services must go through gateways** — never call LLM/weather APIs from services directly

### Backend Layer Flow

```
API Route → CQRS Handler → Service → Repository → Database
                ↓
            Gateway (for external services)
```

### Desktop MVP Flow

```
User Action → View → Presenter → API Client → Backend
                       ↓
                     Model (updated) → Presenter → View (re-render)
```

---

## Folder Structure

```
Assorti/
├── docs/                          # Project documentation (01–13)
├── desktop/
│   └── app/
│       ├── views/                 # PySide6 UI widgets (NO business logic)
│       ├── presenters/            # Presentation logic, API calls
│       ├── models/                # Dataclasses for client-side data
│       ├── shared/                # Base classes, API client, constants
│       ├── widgets/               # Reusable UI components
│       ├── styles/                # QSS stylesheets, theme tokens
│       └── resources/             # Bundled icons, fonts, images
├── backend/
│   └── app/
│       ├── api/                   # FastAPI routers and endpoint wiring
│       ├── core/                  # App bootstrap, middleware, exceptions
│       ├── config/                # Settings and environment config
│       ├── database/              # Session factory, connection management
│       ├── models/                # SQLAlchemy ORM models
│       ├── schemas/               # Pydantic request/response schemas
│       ├── repositories/          # Data access layer
│       ├── services/              # Business logic and orchestration
│       ├── gateways/              # External service integrations (LLM, weather)
│       ├── cqrs/
│       │   ├── commands/          # Write operations
│       │   └── queries/           # Read operations
│       └── utils/                 # Shared helpers
├── database/                      # Migration scripts, seed data
├── assets/                        # Shared static assets
│   ├── icons/
│   ├── images/
│   ├── logos/
│   ├── fonts/
│   └── illustrations/
├── tests/                         # Cross-cutting and integration tests
├── scripts/                       # Build, deploy, utility scripts
└── .cursor/
    └── rules/
        └── assorti.mdc            # Cursor AI development rules
```

---

## Naming Conventions

### Files

| Context | Convention | Example |
|---------|-----------|---------|
| Backend module | snake_case | `clothing_item_service.py` |
| Backend CQRS command | snake_case with verb | `create_clothing_item.py` |
| Backend CQRS query | snake_case with get/list | `get_closet.py` |
| Desktop view | snake_case with `_view` suffix | `closet_view.py` |
| Desktop presenter | snake_case with `_presenter` suffix | `closet_presenter.py` |
| Desktop model | snake_case with `_model` suffix or plain | `clothing_item.py` |
| Desktop widget | snake_case with `_widget` suffix | `item_card_widget.py` |
| Test file | `test_` prefix | `test_clothing_item_service.py` |

### Classes

| Context | Convention | Example |
|---------|-----------|---------|
| Service | `{Entity}Service` | `ClothingItemService` |
| Repository | `{Entity}Repository` | `ClothingItemRepository` |
| Gateway | `{Service}Gateway` | `LLMGateway` |
| ORM Model | `{Entity}` (singular) | `ClothingItem` |
| Pydantic Schema (request) | `{Entity}Create`, `{Entity}Update` | `ClothingItemCreate` |
| Pydantic Schema (response) | `{Entity}Response` | `ClothingItemResponse` |
| CQRS Command | `{Verb}{Entity}Command` | `CreateClothingItemCommand` |
| CQRS Query | `Get{Entity}Query`, `List{Entity}Query` | `GetClosetQuery` |
| View | `{Name}View` | `ClosetView` |
| Presenter | `{Name}Presenter` | `ClosetPresenter` |
| Widget | `{Name}Widget` | `ItemCardWidget` |
| Exception | `{Description}Error` | `ItemNotFoundError` |

### Functions and Methods

| Context | Convention | Example |
|---------|-----------|---------|
| Service method | snake_case verb | `create_item()`, `get_by_user()` |
| Repository method | snake_case verb | `find_by_id()`, `save()` |
| Presenter handler | `on_{action}` | `on_save_item()`, `on_search()` |
| API endpoint | snake_case | `create_clothing_item()` |
| Private method | `_` prefix | `_validate_item()` |

### Variables and Constants

| Context | Convention | Example |
|---------|-----------|---------|
| Variable | snake_case | `clothing_items`, `user_id` |
| Constant | UPPER_SNAKE_CASE | `MAX_PAGE_SIZE`, `TOKEN_EXPIRY` |
| Enum value | UPPER_SNAKE_CASE | `Season.SUMMER` |

### API Routes

- Prefix: `/api/v1/`
- Resource names: plural kebab-case (`/clothing-items`, `/outfits`)
- Actions: sub-resource or verb (`/clothing-items/{id}/favorite`)

---

## Design Language

When implementing UI, strictly follow `docs/07_Design_System.md`. Key tokens:

### Colors
| Token | Hex | Usage |
|-------|-----|-------|
| Black | `#1A1A1A` | Primary text, sidebar |
| White | `#FFFFFF` | Backgrounds, cards |
| Gold | `#C9A96E` | Primary accent, CTAs, active states |
| Soft Rose | `#E8C4C4` | Secondary accent, Adèle branding |
| Warm Gray | `#6B6B6B` | Secondary text |
| Light Gray | `#F5F5F5` | Page backgrounds |

### Typography
- Headings: **Playfair Display**
- Body: **Inter**
- Base size: 14px body, 28px H1, 16px body large

### Spacing
- 4px grid system: 4, 8, 16, 24, 32, 48, 64

### Component Patterns
- Buttons: 8px border radius, Gold primary, ghost secondary
- Cards: 12px border radius, Level 1 shadow, 24px padding
- Inputs: 44px height, 8px border radius, Gold focus ring
- Sidebar: 260px width, Black background, Gold active indicator

Implement these as QSS stylesheets in `desktop/app/styles/`.

---

## Backend Rules

### Layer Responsibilities

| Layer | Does | Does NOT |
|-------|------|----------|
| `api/` | MVC controllers — route definitions, request/response wiring | Business logic, database queries |
| `cqrs/handlers/` | Command/query handlers delegating to services | Business logic duplication |
| `cqrs/dispatchers/` | Route commands and queries to handlers | HTTP handling |
| `services/` | Business rules, orchestration, validation | HTTP handling, direct SQL |
| `repositories/` | Data access, CRUD, queries | Business logic, HTTP handling |
| `gateways/` | External API communication, retry, error translation | Business logic |
| `schemas/` | Request/response validation and serialization | Business logic |
| `models/` | ORM entity definitions | Business logic, validation |
| `cqrs/commands/` | Write-side command objects | Read operations |
| `cqrs/queries/` | Read-side query objects | Write operations |

### Backend Implementation Order

When implementing a new feature, follow this order:
1. ORM model (`models/`)
2. Pydantic schemas (`schemas/`)
3. Repository (`repositories/`)
4. Service (`services/`)
5. CQRS command/query + handler (`cqrs/commands/`, `cqrs/queries/`, `cqrs/handlers/`)
6. API controller route (`api/`)
7. Tests

### Dependency Injection

- Use FastAPI `Depends()` for endpoint-level injection
- Services receive repositories and gateways via constructor
- Repositories receive database session via constructor
- Never instantiate dependencies inside classes — always inject

### Database

- All tables use UUID primary keys
- All user-owned entities have a `user_id` foreign key
- All entities have `created_at` and `updated_at` timestamps
- Migrations managed by Alembic in `database/`
- Never write raw SQL in services — use repository methods

---

## Desktop Rules

### MVP Layer Responsibilities

| Layer | Does | Does NOT |
|-------|------|----------|
| `views/` | Render UI, emit signals on user actions | Business logic, API calls, data validation |
| `presenters/` | Handle user actions, call API, update models, refresh views | Direct widget manipulation beyond paired view |
| `models/` | Hold data structures (dataclasses) | UI logic, API calls |
| `widgets/` | Reusable UI components | Feature-specific business logic |
| `shared/` | Base classes, API client, constants, utilities | Feature-specific code |
| `styles/` | QSS stylesheets, theme definitions | Logic of any kind |

### Desktop Implementation Order

When implementing a new screen, follow this order:
1. Model dataclass (`models/`)
2. View layout (`views/`) — UI only, no logic
3. Presenter (`presenters/`) — wire view signals, call API, update model
4. Widgets if needed (`widgets/`)
5. Register in navigation/router
6. Tests for presenter logic

### View Rules

- Views expose signals for user actions (e.g., `save_clicked = Signal()`)
- Views expose methods for presenters to call (e.g., `display_items(items: list)`)
- Views never import from `presenters/`, `services/`, or make HTTP calls
- Views apply QSS classes for styling — no inline hardcoded colors

### Presenter Rules

- One presenter per view (1:1 pairing)
- Presenter receives API client via constructor injection
- Presenter methods named `on_{action}` for signal handlers
- Presenter transforms API responses into model objects before passing to view

---

## Documentation Rules

### When to Update Documentation

| Change | Documents to Update |
|--------|-------------------|
| New API endpoint | `06_API_Specification.md` |
| New database entity | `05_Database_Design.md`, `11_ERD.md` |
| Architecture change | `04_Architecture.md`, this file |
| New user flow | `08_User_Flows.md` |
| New UI component | `07_Design_System.md` |
| New feature scope | `02_PRD.md`, `03_SRS.md` |
| Sprint progress | `09_Roadmap.md` |
| New UML diagram | `12_UML.md` |
| New test strategy | `13_Test_Plan.md` |

### Documentation Standards
- Use Markdown with clear headings and tables
- Include a Document Information section at the top
- Include a Revision History section at the bottom
- No placeholder text like "TBD" or "TODO" in completed sections
- Keep documentation in sync with implementation — update docs in the same PR as code changes

---

## Git Workflow

### Branching Strategy

```
main (protected, production-ready)
  └── develop (integration branch)
       ├── feature/{short-description}
       ├── fix/{short-description}
       └── docs/{short-description}
```

| Branch | Purpose | Merges Into |
|--------|---------|-------------|
| `main` | Production-ready releases | — |
| `develop` | Integration of completed features | `main` (at release) |
| `feature/*` | New features | `develop` |
| `fix/*` | Bug fixes | `develop` |
| `docs/*` | Documentation updates | `develop` |

### Branch Naming

- `feature/closet-item-crud`
- `feature/adelle-chat-ui`
- `fix/login-token-refresh`
- `docs/api-spec-update`

### Pull Request Rules
- All changes go through pull requests — no direct commits to `main` or `develop`
- PR title follows commit message convention
- PR must pass all CI checks (lint, type check, tests)
- PR must be reviewed before merge
- Keep PRs focused — one feature or fix per PR

---

## Commit Message Convention

Follow **Conventional Commits**:

```
{type}({scope}): {description}

[optional body]

[optional footer]
```

### Types

| Type | Usage |
|------|-------|
| `feat` | New feature |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `style` | Code style (formatting, no logic change) |
| `refactor` | Code change that neither fixes a bug nor adds a feature |
| `test` | Adding or updating tests |
| `chore` | Build process, tooling, dependencies |

### Scopes

| Scope | Area |
|-------|------|
| `backend` | Backend server code |
| `desktop` | Desktop client code |
| `database` | Migrations, seeds, schema |
| `docs` | Documentation |
| `ci` | CI/CD configuration |
| `assets` | Static assets |

### Examples

```
feat(backend): add clothing item CRUD endpoints
feat(desktop): implement closet grid view with filters
fix(backend): handle expired refresh token gracefully
docs(docs): complete API specification for outfit endpoints
test(backend): add unit tests for AdelleService
refactor(desktop): extract ItemCardWidget from closet view
chore(ci): add ruff linting to pre-commit hooks
```

### Rules
- Use imperative mood: "add" not "added" or "adds"
- Keep subject line under 72 characters
- No period at the end of the subject line
- Reference issue numbers in footer when applicable: `Closes #42`

---

## Key Reference Documents

Read these documents for detailed specifications before implementing:

| Priority | Document | When to Read |
|----------|----------|-------------|
| 1 | This file (`10_AI_Context.md`) | Always, before any work |
| 2 | `04_Architecture.md` | Before any architectural decision |
| 3 | `06_API_Specification.md` | Before implementing backend endpoints |
| 4 | `05_Database_Design.md` | Before implementing models/repositories |
| 5 | `07_Design_System.md` | Before implementing any UI |
| 6 | `08_User_Flows.md` | Before implementing any screen flow |
| 7 | `03_SRS.md` | For detailed functional requirements |
| 8 | `11_ERD.md` | For entity relationships |
| 9 | `13_Test_Plan.md` | Before writing tests |

---

## Quick Decision Guide

| Question | Answer |
|----------|--------|
| Where does business logic go? | Backend: `services/`. Desktop: `presenters/` |
| Where do I add a new API endpoint? | `backend/app/api/` → route file per resource |
| Where do I add a new screen? | `desktop/modules/<feature>/` (view.py, presenter.py, model.py) |
| How do I call the LLM? | Through `LLMGateway` in `gateways/`, never directly |
| Can I put validation in the view? | No. Presentation validation in presenter; business validation in service |
| Can I skip CQRS for simple CRUD? | Use CQRS for all operations — consistency over convenience |
| Should I create a new folder? | No. Use existing structure. Ask user if truly needed |
| Should I add a new dependency? | Ask user first. Document in this file if approved |

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-07-25 | Assorti Team | Initial AI context document |
