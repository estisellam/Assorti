# Part A — Foundations (Chapters 1–10)

Inspected for this part (non-exhaustive but authoritative):  
`desktop/app.py`, `desktop/app/main.py`, `desktop/main_window.py`, `desktop/core/navigation.py`, `desktop/core/api_client.py`, `desktop/core/auth_session.py`, `desktop/shared/base.py`, `desktop/modules/auth/*`, `backend/app/main.py`, `backend/app/config/settings.py`, `backend/app/core/dependencies.py`, `backend/app/core/security.py`, `backend/app/api/auth.py`, `backend/app/services/auth_service.py`, `backend/app/cqrs/dispatchers/command_dispatcher.py`, `backend/app/cqrs/registration.py`, `docker-compose.yml`.

---

# Chapter 1 — Repository Structure

## Overview
Assorté is a **multi-process** system in one git repository: PySide6 desktop client, FastAPI backend, optional React frontend, Alembic migrations, tests, docs, uploads, and ops scripts.

## Why it exists
Separation by **runtime responsibility**: UI process, API process, LLM process (Ollama), and persistent storage.

## Important folders (as implemented)

| Path | Role |
|------|------|
| `desktop/` | Primary desktop product (MVP modules) |
| `backend/app/` | FastAPI application package |
| `backend/alembic/` | Schema migration history (`0001`…`0010`) |
| `database/` | Default SQLite file location (`settings.database_url`) |
| `uploads/` | Clothing images, avatars, temporary garments |
| `tests/` | pytest: `ai`, `cqrs`, `database`, `desktop`, `events`, `services` |
| `scripts/` | Azure migrate/verify, Adèle benchmarks |
| `docs/` | Specs + this defense guide + screenshots |
| `frontend/` | Separate React/Vite UI (`frontend/src/pages/*`) |
| `assets/` | Brand/media assets |
| Root `*.md` | Architecture narratives — secondary to code |

## Execution flow (cold start)
See Chapter 2. Structure alone does not execute; processes do.

## Technologies
Git monorepo; Python packages via `PYTHONPATH`; Node only for `frontend/`.

## Design patterns
Layered architecture; modular feature folders under `desktop/modules/` and `backend/app/`.

## Advantages
Clear process boundaries; testable backend; desktop can change UI without schema changes.

## Disadvantages
Two UIs (`desktop` + `frontend`) can confuse examiners; must state which you demo.

## What I must know by heart
- Product demo path = `desktop/app.py` + FastAPI + Ollama.
- Images live under `uploads/`, served at `/uploads`.
- Migrations live in `backend/alembic/versions/`.

### 10 Typical examiner questions
1. Why not one folder with UI and SQL together?  
2. What does `uploads/` store vs the database?  
3. Is `frontend/` required to run Assorté?  
4. Where are Alembic revisions?  
5. What does `docker-compose.yml` run?  
6. Where is configuration loaded?  
7. What is `scripts/migrate_sqlite_to_azure.py` for?  
8. Why keep `tests/` separate?  
9. What is `database/assorti.db` vs Azure?  
10. Which README claims might overstate implementation?

### Excellent short answers
1. “Desktop must not own business rules or SQL; FastAPI is the system of record.”  
2. “Binary files on disk; metadata and FK relationships in SQL.”  
3. “No — desktop boots without it; frontend is a parallel web client in-repo.”  
4. “`backend/alembic/versions/0001_…` through `0010_event_store_versioning.py`.”  
5. “Only the `ollama` service on port 11434.”  
6. “`backend/app/config/settings.py` via pydantic-settings and root `.env`.”  
7. “One-time idempotent copy of SQLite rows into Azure SQL.”  
8. “Regression proof for CQRS, dual DB, AI, desktop widgets.”  
9. “Default local SQLite URL; production can set `mssql+pyodbc://…`.”  
10. “I always verify against `main.py` and module code, not marketing docs.”

### Common mistakes
- Calling Assorté “only a Qt app” or “only a website.”  
- Claiming Docker runs the full stack.  
- Saying images are BLOBs in Azure SQL (they are not).

### One-minute explanation
“Assorté’s repo separates a PySide6 desktop, a FastAPI backend, Alembic migrations, filesystem uploads, tests, and an optional React frontend. Ollama is the only Compose service. I defend the desktop+API path.”

### Five-minute explanation
Walk the tree table above; mention boot commands; mention dual DB via `DATABASE_URL`; mention CQRS under `backend/app/cqrs/`; mention AI under `backend/app/ai/`.

---

# Chapter 2 — Desktop Architecture

## Overview
Composition root: `DesktopApplication` in `desktop/app.py`. After login, `MainWindow` owns sidebar + content host and constructs feature MVP triples.

## Why it exists
Native desktop UX (Quiet Luxury) with JWT calls to the backend.

## Important classes

### `DesktopApplication` (`desktop/app.py`)
**Constructor order (do not reorder mentally):**
1. `QApplication(sys.argv)` — Qt process singleton for UI.
2. Import/configure theme (`configure_application`, `application_stylesheet`).
3. `AuthSession()` — in-memory token/user.
4. `SessionLifecycleManager(session, on_return_to_login=…)` — sign-out / 401 handling.
5. `ApiClient(API_BASE_URL, on_authentication_failure=lifecycle.handle_authentication_failure)`.
6. `LoginView` / `RegisterView` + `LoginModel` + presenters.
7. Connect `login_view.register_requested` → `_show_register`.

**Attributes owned:** `qt_application`, `session`, `session_lifecycle`, `api_client`, `login_view`, `register_view`, `login_model`, `login_presenter`, `register_presenter`, `main_window` (nullable), `navigation` (nullable).

**Methods**
- `run()` — `login_view.show()` then `exec()`; `api_client.close()` in `finally`.
- `_open_main_window()` — builds `NavigationManager`, `MainWindow`, shows it, closes auth windows.
- `_return_to_login(notice)` — close/delete main window, `navigation.reset()`, `session.clear()`, show login.
- `_show_register` / `_show_login` — toggle auth windows.

**Lifetime:** Lives for entire process. Owns auth UI until main window; after auth, still owns session/api/lifecycle.

**What breaks if removed:** No app. If `_open_main_window` skipped → stuck on login forever after success.

### Stub: `desktop/app/main.py`
Creates `QApplication`, `configure_application`, `exec()` — **never** opens login or `MainWindow`.  
**Label for defense:** “Incomplete alternate entry; real entry is `desktop/app.py`.”

### `MainWindow` (`desktop/main_window.py`)
- Subclasses `QMainWindow`.
- Builds `_content_host` with margins; `navigation.set_content_host`.
- `_register_routes` for: `analytics`, `calendar`, `dashboard`, `wardrobe`, `outfits`, `profile`, `stylist`.
- Initial `navigate("dashboard")`.
- Each `_create_*` builds View+Model+Presenter and `_track_presenter` to retain presenter references.

**Why `_track_presenter`:** Views are cached by `NavigationManager`. Presenters are Python objects connected to signals; without a strong reference they can be garbage-collected while the view still exists → “clicks do nothing.”

## Execution flow — app launch to Overview
```text
main() → DesktopApplication() → run()
  → LoginView.show() → Qt event loop
  → (auth success) → _open_main_window()
    → NavigationManager + MainWindow
    → navigate("dashboard")
      → DashboardView + DashboardModel + DashboardPresenter
```

## Technology pause: **MVP** (see Ch. 4) and **Qt Event Loop** (see Ch. 3)

## Advantages
Feature modules isolated; shell stays thin; shared `ApiClient`/`AuthSession`.

## Disadvantages / debt
- LoginModel stores only `{"email": email}` as user until `/auth/me` sync (MainWindow calls `_sync_session_user_from_api`).
- `desktop/app/main.py` stub.
- Presenter lists must be maintained manually.

## What I must know by heart
- Entry = `desktop/app.py`.
- First authenticated route = `"dashboard"`.
- Presenters must be retained.

### Defense Q (sample)
**Q:** Who creates `MainWindow`?  
**A:** `DesktopApplication._open_main_window` after `LoginPresenter` calls `on_authenticated`.

---

# Chapter 3 — PySide6 and Qt

## Technology pause: PySide6 / Qt

| Question | Answer for Assorté |
|----------|-------------------|
| Problem solved | Cross-platform native UI with rich widgets, stylesheets, charts, threads |
| How it works | `QApplication` event loop dispatches input/paint/timers; widgets are C++ objects wrapped in Python |
| Why here | Desktop product requirement; charts (`QtCharts`); precise layout control for Quiet Luxury |
| Alternatives | Electron/web-only, Tkinter, Dear PyGui |
| Why not | Electron heavier; web already exists as `frontend/` but product demo is native desktop |

## Concepts used in *this* codebase

| Concept | Where |
|---------|--------|
| `QApplication` | `desktop/app.py` |
| `QMainWindow` | `MainWindow` |
| `QWidget` / layouts | Every view |
| Signals/Slots | e.g. `LoginView.login_requested` → `LoginPresenter._handle_login_requested` |
| QSS | `main_window.qss`, module `*.qss`, `shared/theme.py` |
| `QThread` workers | Dashboard, Analytics, Calendar, Stylist presenters |
| QtCharts | `desktop/modules/analytics/chart_widgets.py` |

## Threading (implemented)
Workers move to `QThread`; results marshalled with `QueuedConnection` back to GUI thread. Presenters keep `_workers` / `_threads` lists and release on finish.

**Why:** Avoid blocking UI during HTTP (especially Adèle’s 120s AI timeout in `ApiClient.AI_REQUEST_TIMEOUT`).

**What breaks if network runs on GUI thread:** Frozen window during outfit generation.

## Ownership / memory
Qt parent-child: child widgets deleted with parent.  
`NavigationManager.reset` calls `deleteLater()` on cached views.  
`DesktopApplication._return_to_login` calls `main_window.deleteLater()`.

## What I must know by heart
- UI updates must happen on the GUI thread.
- `show()` on a parentless widget can create a **separate top-level window** (real bug fixed for analytics loading overlay).

---

# Chapter 4 — MVP Architecture

## Technology pause: MVP

| | |
|--|--|
| Problem | Separate UI rendering from presentation logic and data access |
| How | View emits events; Presenter handles; Model talks to API/data |
| Why Assorté | Project rule + testable presenters; Views stay dumb |
| Alternatives | MVC (controller+view fused differently), MVVM (bindings), Fat widgets |
| Why not MVC here | Desktop uses Presenter coordinating View signals explicitly (`BasePresenter`) |

## Implementation
`desktop/shared/base.py`:
- `BaseView(QWidget)` — `route_name`, `page_title`
- `BaseModel` — empty marker
- `BasePresenter[ViewT, ModelT]` — stores `view`, `model`

**Example login (real code path):**
```text
LoginView (signal login_requested)
  → LoginPresenter._handle_login_requested
    → LoginModel.login → ApiClient.login
    → AuthSession.set_authenticated
    → on_authenticated callback → open MainWindow
```

View methods used by presenter: `show_error`, `clear_error`, `set_loading` — no HTTP in the view.

## Advantages
Clear defense story; modules consistent.

## Disadvantages
Boilerplate View/Presenter/Model per feature; easy to accidentally put logic in Views (project forbids it).

### One-minute
“Each desktop feature is MVP: View is Qt only, Presenter handles actions, Model calls the API client.”

---

# Chapter 5 — Navigation System

## Important class: `NavigationManager` (`desktop/core/navigation.py`)

**Attributes:** `_routes: dict[str, ViewFactory]`, `_cached_views`, `_current_route`, `_content_host`.

**Methods**
- `set_content_host(widget)` — must have a layout.
- `register(name, factory)` — lazy constructors from `MainWindow`.
- `navigate(name)` — create/cache view; strip previous widgets from layout (`setParent(None)`, `hide()`); `addWidget` + `show()`.
- `reset()` — `deleteLater` all cached views; clear host layout (sign-out).
- `get_cached_view` / `has_route` / `current_route`.

**Object lifetime:** Views persist across revisits (cache). Presenters retained by `MainWindow._presenters`.

**What breaks if cache removed:** Heavier reloads; may re-trigger presenter `load()` side effects depending on factory.

**What breaks if `show()` without parenting:** Extra windows.

Sidebar routes in `MainWindow._build_navigation_panel`:  
`dashboard`, `analytics`, `wardrobe`, `outfits`, `calendar`, `stylist` (+ `profile` via sidebar profile control).

---

# Chapter 6 — Authentication (Desktop + Backend)

## Desktop flow (implemented)

```text
User clicks Sign In
 → LoginView._emit_login_requested
 → signal login_requested(email, password)
 → LoginPresenter._handle_login_requested
    validate non-empty
    set_loading(True)
    LoginModel.login
      ApiClient.login → POST /auth/login JSON {email,password}
    set_loading(False)
    AuthSession.set_authenticated(token, {email})
    on_authenticated() → DesktopApplication._open_main_window
 → MainWindow may sync full user via GET /auth/me
```

## Backend flow (implemented)

```text
POST /api/v1/auth/login
 → auth.login_user (backend/app/api/auth.py)
 → CommandDispatcher.execute(LoginUserCommand)
 → LoginUserCommandHandler → AuthService.login
 → UserRepository lookup + verify_password
 → create_access_token(user.id)  # JWT sub=user UUID
 → optional EventStoreService.append USER_LOGGED_IN (audit-style)
 → TokenResponse {access_token, token_type, expires_in}
```

## Security primitives (`backend/app/core/security.py`)
- `hash_password` / `verify_password` — **bcrypt**, 12 rounds.
- `create_access_token` / `decode_access_token` — **python-jose** JWT, HS256, `settings.secret_key`, exp from `access_token_expire_minutes`.

## AuthSession (`desktop/core/auth_session.py`)
Runtime memory only — **not** persisted to disk. `clear()` on sign-out.

## Technology pause: JWT
- Problem: Stateless API auth after login.
- How: Signed claims (`sub`, `exp`); FastAPI `OAuth2PasswordBearer` extracts Bearer token; DI loads `User`.
- Why: Fits FastAPI; desktop stores token in `AuthSession`.
- Alternatives: Server sessions/cookies — heavier for desktop API client.
- Defense: “Token is bearer JWT; password never stored plaintext; bcrypt hashes in `users.password_hash`.”

### Common student mistake
Claiming desktop validates passwords locally — it does not.

---

# Chapter 7 — API Client

## Class `ApiClient` (`desktop/core/api_client.py`)

**Constructor:** `base_url`, `timeout=30`, optional `on_authentication_failure`. Creates `httpx.Client`.

**Important methods:** `login`, `register`, `get`, `post`, `put`, `patch`, `delete`, upload helpers, `close`.

**Timeouts:** Default 30s; AI paths can use `AI_REQUEST_TIMEOUT = 120.0`.

**Errors:** `ApiClientError`, `SessionExpiredError` — 401 triggers `on_authentication_failure` → session lifecycle returns to login.

**logout():** Currently clears nothing meaningful (stub docstring “Clear client-side…” empty body) — session clear is elsewhere.

## Technology pause: httpx
Synchronous client used from GUI thread or worker threads depending on presenter. Stylist/dashboard use background threads for long calls.

---

# Chapter 8 — Backend Architecture

## Layers (as coded)

```text
api/ or ai/routers/   → thin HTTP (CQRS dispatch)
cqrs/                 → Command/Query + handlers + registration
services/             → business orchestration
repositories/         → SQLAlchemy queries
models/               → ORM tables
events/               → aggregates, projections (clothing/outfit)
gateways/ + ai/gateway→ Ollama etc.
database/             → engine, sessions, dialects
```

## Entry: `backend/app/main.py`
- Lifespan: `setup_logging`; on shutdown `engine.dispose()`.
- CORS from settings.
- Exception handlers: `AppError`, validation, HTTP.
- Routers under `settings.api_v1_prefix` (`/api/v1`): auth, categories, clothing_items, outfits, wardrobe_analytics, calendar_events, conversations.
- Static mount `/uploads`.
- Health `GET /api/v1/health` — **CQRS-exempt** (`tests/cqrs/test_api_cqrs_coverage.py`).

## Settings (`backend/app/config/settings.py`)
Notable fields: `database_url`, pool settings, JWT, `ollama_*`, `adelle_*`, `rag_*`, CORS lists with comma-separated validator.

---

# Chapter 9 — FastAPI

## Technology pause: FastAPI
- Problem: Typed HTTP API with validation and OpenAPI.
- How: Path operations, Pydantic models, Depends injection, Starlette under the hood.
- Why: Python alignment with desktop; automatic docs at `/docs`.
- Alternatives: Flask/Django REST — more boilerplate for modern typing.

## Assorté usage
Routers return response models; business logic not inline — dispatched to CQRS.

---

# Chapter 10 — Dependency Injection

## Technology pause: DI
- Problem: Construct graphs of repositories/services/gateways per request without globals everywhere.
- How in FastAPI: `Depends(get_*)` functions in `backend/app/core/dependencies.py` (~600 lines).
- Why: Testability; single wiring place for CQRS dispatchers and Adèle.

## Key factories (names exist in code)
`get_db`, `get_user_repository`, …, `get_auth_service`, `get_command_dispatcher`, `get_query_dispatcher`, `get_adelle_service`, Ollama/RAG builders, wardrobe caches, etc.

`CurrentUser` dependency: decode JWT → load user → reject inactive.

`build_command_dispatcher` / `build_query_dispatcher` in `cqrs/registration.py` register all domain handlers.

### What breaks without DI
Handlers constructing their own sessions → leaks, inconsistent transactions, untestable graphs.

---

## Part A — Cross-cutting defense checklist
- [ ] Explain process diagram Desktop ↔ API ↔ DB ↔ Ollama ↔ uploads  
- [ ] Explain login end-to-end with real class names  
- [ ] Admit stub `desktop/app/main.py` and parallel `frontend/`  
- [ ] Explain why presenters are retained  
- [ ] Explain JWT + bcrypt locations  
