# MVC — Backend Controller Layer

Assorté uses **two presentation patterns**:

| Client | Pattern | Location |
|--------|---------|----------|
| **Desktop** | **MVP** (Model–View–Presenter) | `desktop/modules/*/` |
| **Backend** | **MVC** (Model–View–Controller) | `backend/app/api/` |

The desktop intentionally remains MVP. The backend satisfies the university **MVC** requirement through FastAPI routers acting as **Controllers**.

---

## Backend MVC Mapping

```
HTTP Request
     │
     ▼
┌─────────────────────────────────────┐
│  Controller  (app/api/*.py)         │  ← FastAPI routers
│  Validates input, auth, HTTP codes  │
└──────────────┬──────────────────────┘
               │
     ┌─────────┴──────────┐
     ▼                    ▼
┌─────────────┐    ┌─────────────┐
│  Command    │    │  Query      │     ← CQRS dispatchers
│  Dispatcher │    │  Dispatcher │
└──────┬──────┘    └──────┬──────┘
       │                  │
       └────────┬─────────┘
                ▼
┌─────────────────────────────────────┐
│  Service Layer (app/services/)      │  ← Business logic (single source of truth)
└──────────────┬──────────────────────┘
               ▼
┌─────────────────────────────────────┐
│  Repository (app/repositories/)     │  ← Data access
└──────────────┬──────────────────────┘
               ▼
┌─────────────────────────────────────┐
│  SQLAlchemy Model (app/models/)     │  ← Persistence model
└─────────────────────────────────────┘
```

| MVC Role | Assorté Implementation |
|----------|------------------------|
| **Model** | SQLAlchemy ORM models + Pydantic response schemas |
| **View** | JSON HTTP responses (FastAPI `response_model`) |
| **Controller** | FastAPI routers in `backend/app/api/` and `backend/app/ai/routers/` |

---

## Controller Modules

| Controller | File | Domain |
|------------|------|--------|
| Auth | `backend/app/api/auth.py` | Registration, login, profile |
| Categories | `backend/app/api/categories.py` | Category lookup |
| Clothing Items | `backend/app/api/clothing_items.py` | Wardrobe CRUD (CQRS wired) |
| Outfits | `backend/app/api/outfits.py` | Outfit CRUD (CQRS wired) |
| Wardrobe Analytics | `backend/app/api/wardrobe_analytics.py` | Dashboard analytics (CQRS query) |
| Calendar | `backend/app/api/calendar_events.py` | Calendar events |
| Conversations | `backend/app/ai/routers/conversations.py` | Adèle AI chat |

Controllers **never** contain business rules. They parse HTTP, invoke CQRS dispatchers or services, and serialize responses.

---

## Desktop MVP (unchanged)

The desktop does **not** use MVC. It uses MVP:

- **View** — PySide6 widgets (`view.py`)
- **Presenter** — presentation logic (`presenter.py`)
- **Model** — API client + DTOs (`model.py`)

See [`MVP.md`](MVP.md) for desktop architecture.

---

## Related Documentation

- [`CQRS.md`](CQRS.md)
- [`ARCHITECTURE.md`](ARCHITECTURE.md)
- [`docs/ARCHITECTURE_GUIDE.md`](docs/ARCHITECTURE_GUIDE.md)
