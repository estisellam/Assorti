# Part E — Strengths, Debt, Future & Final Defense Pack (Chapters 38–40)

---

# Chapter 38 — Project Strengths (code-backed)

1. **Clear process split** — desktop MVP vs FastAPI system of record.  
2. **CQRS discipline** — routers dispatch; coverage test enforces dispatcher params; health exempt.  
3. **Dual database** — dialect helpers + Alembic + real Azure fixes (cascades, GROUP BY, booleans).  
4. **Event sourcing** for clothing/outfit with versioned events and projections.  
5. **Local AI** via Ollama + substantial Adèle orchestration (engines + grounding).  
6. **RAG** with local vector store path.  
7. **Uploads** cleanly separated from SQL.  
8. **Regression tests** across AI, CQRS, desktop, events, dual DB.  
9. **Session lifecycle** handles 401 → login.  
10. **Quiet Luxury UI** implemented in QSS + editorial layouts.

---

# Chapter 39 — Technical Debt (be honest)

| Debt | Evidence | Risk |
|------|----------|------|
| Stub desktop entry | `desktop/app/main.py` | Confusion about boot |
| Parallel web app | `frontend/` | Scope questions |
| Login user stub | `LoginModel` sets `user={"email"}` until `/me` | Incomplete profile until sync |
| `ApiClient.logout` empty | `api_client.py` | Cleanup elsewhere |
| Soft event append failures | `EventStoreService.append` returns `None` | Silent audit gaps |
| Giant `AdelleService` | 3700+ lines | Hard to maintain; god-object smell |
| Presenter retention manual | `MainWindow._track_presenter` | Easy to forget on new routes |
| CORS defaults include Vite | `settings.py` 5173 | Implies web client coupling |

**How to answer:** “I would split Adèle into use-case services; delete or finish stub entry; document frontend as optional; harden event append error policy.”

---

# Chapter 40 — Future Improvements (realistic)

- Split Adèle orchestration into focused application services.  
- Finish or remove `desktop/app/main.py`.  
- Clarify `frontend/` status (ship or archive).  
- Stronger event-store failure handling / outbox.  
- Packaged installers from `assorte.spec`.  
- Expand projection rebuild tooling UX.  
- Optional cloud LLM gateway behind same `LLMGateway` interface.  
- Persist desktop session securely (keychain) if product requires remember-me — **not implemented today** (`AuthSession` is memory-only).

---

# Final 1 — Architecture diagram

```text
┌─────────────────────────────────────┐
│ desktop/app.py                      │
│  DesktopApplication                 │
│   AuthSession + ApiClient(httpx)    │
│   Login/Register MVP                │
│   MainWindow + NavigationManager    │
│   modules/* View-Presenter-Model    │
│   QThread workers (dash/AI/…)       │
└───────────────┬─────────────────────┘
                │ HTTP JWT Bearer
                ▼
┌─────────────────────────────────────┐
│ backend/app/main.py (FastAPI)       │
│  /api/v1/* routers → CQRS           │
│  dependencies.py wiring             │
│  services + repositories           │
│  events (clothing/outfit ES)        │
│  ai/* AdelleService + RAG + Ollama  │
│  StaticFiles /uploads               │
└───────┬─────────────┬───────────────┘
        │             │                │
        ▼             ▼                ▼
   SQLAlchemy    uploads/         Ollama
   SQLite or     clothing-items   :11434
   Azure SQL     user-avatars     (compose)
```

---

# Final 2 — Request flow diagram (canonical write)

```text
Widget signal
 → Presenter method
 → Model / ApiClient
 → FastAPI route
 → CommandDispatcher.execute(Command)
 → CommandHandler.handle
 → Service method
 → Repository / EventStore / Gateway
 → Session commit
 → Response schema
 → Presenter updates View
```

**Read path:** same but `QueryDispatcher` + Query types.

---

# Final 3 — Class interaction (login)

```text
LoginView --login_requested--> LoginPresenter
LoginPresenter --> LoginModel.login
LoginModel --> ApiClient.login
ApiClient --> POST /auth/login
login_user --> CommandDispatcher --> LoginUserCommandHandler
Handler --> AuthService.login
AuthService --> UserRepository + security.verify_password
AuthService --> create_access_token
AuthService --> EventStoreService.append (audit)
TokenResponse --> ApiClient --> LoginResult
LoginPresenter --> AuthSession.set_authenticated
LoginPresenter --> on_authenticated
DesktopApplication._open_main_window --> MainWindow
```

---

# Final 4 — Cheat sheet: 100 facts

1. Desktop entry: `desktop/app.py`.  
2. Stub entry: `desktop/app/main.py`.  
3. Backend entry: `backend/app/main.py`.  
4. API prefix: `/api/v1`.  
5. Compose runs only Ollama.  
6. MVP bases: `desktop/shared/base.py`.  
7. Navigation: `desktop/core/navigation.py`.  
8. Routes registered in `MainWindow._register_routes`.  
9. First route: `dashboard`.  
10. Presenters retained via `_track_presenter`.  
11. Auth memory: `AuthSession`.  
12. HTTP: `httpx` in `ApiClient`.  
13. AI timeout: 120s constant.  
14. Default API: `http://127.0.0.1:8000/api/v1`.  
15. Login POST `/auth/login`.  
16. Register POST `/auth/register`.  
17. Profile GET `/auth/me`.  
18. JWT HS256 via `python-jose`.  
19. Passwords: bcrypt 12 rounds.  
20. Token `sub` = user UUID string.  
21. Settings: `backend/app/config/settings.py`.  
22. Default DB: `sqlite:///./database/assorti.db`.  
23. Dialect helpers: `database/dialects.py`.  
24. Engine: `create_app_engine`.  
25. Sessions: `get_db`.  
26. Models: User, Category, ClothingItem, Outfit, OutfitItem, CalendarEvent, AIConversation, AIMessage, Event.  
27. UUIDs as PKs.  
28. Clothing images path column `image_path`.  
29. Uploads root project `uploads/`.  
30. Mount `/uploads`.  
31. Max image 5MB.  
32. Alembic head `0010_event_store_versioning`.  
33. CQRS commands/queries in `cqrs/`.  
34. Dispatchers raise if handler missing.  
35. Registration builds full handler map.  
36. Health exempt from CQRS.  
37. Coverage test enforces dispatchers on routes.  
38. Services: auth, category, clothing, outfit, calendar, event_store.  
39. Event store append-only `events` table.  
40. Unique aggregate version constraint.  
41. Clothing/Outfit aggregates + projections.  
42. Auth events are audit-style append.  
43. OCC via expected_version / ConcurrencyConflictError.  
44. SQL Server cascade path fixes in models.  
45. Conversation list uses scalar subquery.  
46. Azure error 8120 was GROUP BY issue.  
47. Adèle: `AdelleService`.  
48. Send path: `SendMessageCommand`.  
49. Ollama chat `/api/chat`.  
50. Default model `llama3.2`.  
51. Embeddings `nomic-embed-text`.  
52. RAG vectors JSON path setting.  
53. Intent detector service.  
54. Prompt builder + registry.  
55. Response validator/enricher.  
56. Rule-based outfit engine exists.  
57. Fashion intelligence evaluators exist.  
58. Reasoning agent exists.  
59. Wardrobe context builder exists.  
60. Caches: context + wardrobe index.  
61. Conversation `session_state` JSON.  
62. Structured message payloads JSON.  
63. Desktop stylist uses QThread.  
64. Dashboard/analytics/calendar also QThread.  
65. QtCharts in analytics `chart_widgets.py`.  
66. Analytics loading must be parented.  
67. QChart margins need `QMargins`.  
68. Wardrobe filters include color field in layout.  
69. Filter change reloads via presenter `load`.  
70. Categories from `/categories`.  
71. Favorites on clothing and outfits.  
72. Calendar can link outfits.  
73. Profile avatar upload/delete commands.  
74. CORS list supports comma env parsing.  
75. `NoDecode` on CORS list fields.  
76. Exception handlers for AppError.  
77. Graceful AI failures return chat-safe responses.  
78. Migrate script: `scripts/migrate_sqlite_to_azure.py`.  
79. Verify script: `scripts/verify_cloud_database.py`.  
80. Tests under `tests/*`.  
81. Frontend is React/Vite parallel UI.  
82. Desktop does not import frontend.  
83. Navigation caches views.  
84. Sign-out resets navigation + clears session.  
85. MainWindow syncs user from API.  
86. LoginModel initially stores email-only user dict.  
87. OutfitItem join table.  
88. Category required on clothing (`category_id`).  
89. Fashion metadata JSON on clothing.  
90. Analysis status string field.  
91. Event metadata column named `metadata` mapped as `event_metadata`.  
92. Pool settings apply to non-SQLite.  
93. `fast_executemany` for SQL Server.  
94. Quiet Luxury via QSS object names.  
95. Sidebar routes omit separate top-level windows.  
96. Static health payload via `get_health_payload`.  
97. DI constructs Adèle graph per request/app deps.  
98. OAuth2 password bearer tokenUrl login.  
99. Project Python ≥3.11 (pyproject).  
100. Defense motto: **code over README**.

---

# Final 5 — Top 50 defense questions

1. What is Assorté?  
2. Why desktop + backend instead of desktop-only DB?  
3. Why FastAPI?  
4. Why PySide6?  
5. What is MVP here?  
6. Why not put SQL in Views?  
7. Trace login end-to-end.  
8. How is the password stored?  
9. What is in the JWT?  
10. Where is the token kept on desktop?  
11. What happens on 401?  
12. What is CQRS in this repo?  
13. Which endpoint skips CQRS?  
14. How are handlers registered?  
15. What is the Repository Pattern here?  
16. What does a Service do vs Repository?  
17. Name all ORM models.  
18. Why UUIDs?  
19. How do outfits relate to clothing?  
20. What is Event Sourcing here?  
21. Which aggregates are event-sourced?  
22. What is a projection?  
23. What is OCC / version conflict?  
24. Why Alembic?  
25. How do you migrate Azure?  
26. SQLite vs SQL Server differences you hit?  
27. Why did conversation list 500 on Azure?  
28. How did you fix it?  
29. Where are images stored?  
30. How are they served?  
31. What is Adèle?  
32. Does one LLM call build outfits alone?  
33. What is Ollama’s role?  
34. What is RAG here?  
35. Where are vectors stored by default?  
36. How does intent detection fit?  
37. How is chat history persisted?  
38. What is `session_state`?  
39. Why QThread in stylist/dashboard?  
40. What is NavigationManager?  
41. Why cache views?  
42. Why retain presenters?  
43. What modules exist in desktop?  
44. How do wardrobe filters reach SQL?  
45. What was wrong with filter dropdowns?  
46. What was wrong with Insights extra window?  
47. How do you test CQRS coverage?  
48. What would you refactor first?  
49. Is `frontend/` required?  
50. If sessions aren’t closed, what happens?

### Answer strategy
- Start with **architecture sentence**, then **named types/paths**, then **tradeoff**.  
- If unsure: “I would verify in `<path>`” beats inventing.

---

# One-minute project pitch (memorize)

“Assorté is an AI-powered wardrobe desktop app. The PySide6 client uses MVP and talks to a FastAPI backend over JWT. The backend uses repositories, services, CQRS, and event sourcing for clothing and outfits, with SQLite or Azure SQL. Adèle orchestrates local Ollama, RAG, and deterministic outfit engines. Images live on disk under uploads. I can walk any feature from a Qt signal to SQL.”

---

# Five-minute pitch (memorize outline)

1. Problem: organize wardrobe + styled advice.  
2. Architecture diagram (desktop/API/DB/Ollama/uploads).  
3. MVP + navigation.  
4. CQRS + layers.  
5. Dual DB + one Azure bug story.  
6. Event sourcing scope.  
7. Adèle pipeline (intent → context → engine/LLM → validate → persist).  
8. Tests + debt honesty.  
9. Demo path commands.

---

*End of study guide. Revisit PART_A–D for chapter drills; use this finale the night before.*
