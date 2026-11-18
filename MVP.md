# Desktop MVP Pattern

The Assorté desktop client uses **Model–View–Presenter (MVP)** with **PySide6**. Business logic and API calls belong in presenters; views render state and capture input only.

---

## Layer Responsibilities

| Layer | Responsibility | Must NOT |
|-------|----------------|----------|
| **View** | Render UI, emit signals on user action | Call API, contain business rules |
| **Presenter** | Handle actions, call API client, update model, refresh view | Import widget internals beyond its paired view |
| **Model** | Hold client-side state as dataclasses | Import PySide6 or httpx |

---

## Module Structure

Each feature is a self-contained module under `desktop/modules/`:

```text
desktop/modules/<feature>/
├── model.py       — dataclasses for module state
├── view.py        — PySide6 widgets and layouts
├── presenter.py   — action handlers and API orchestration
└── <feature>.qss  — module-specific styles (optional)
```

### Implemented Modules

| Module | Model | Presenter | View |
|--------|-------|-----------|------|
| Auth | `auth/model.py` | `auth/presenter.py`, `register_presenter.py` | `auth/view.py`, `register_view.py` |
| Dashboard | `dashboard/model.py` | `dashboard/presenter.py` | `dashboard/view.py` |
| Wardrobe | `wardrobe/model.py` | `wardrobe/presenter.py` | `wardrobe/view.py` |
| Outfits | `outfits/model.py` | `outfits/presenter.py` | `outfits/view.py` |
| Stylist | `stylist/model.py` | `stylist/presenter.py` | `stylist/view.py` |
| Calendar | `calendar/model.py` | `calendar/presenter.py` | `calendar/view.py` |
| Profile | `profile/model.py` | `profile/presenter.py` | `profile/view.py` |

---

## Interaction Flow

```text
User click/input
    → View emits signal
    → Presenter slot receives event
    → Presenter calls ApiClient (desktop/core/api_client.py)
    → Presenter updates Model
    → Presenter calls View refresh methods
    → View re-renders
```

---

## Shared Infrastructure

| Path | Purpose |
|------|---------|
| `desktop/core/api_client.py` | HTTP client for backend REST API |
| `desktop/core/auth_session.py` | JWT token storage |
| `desktop/core/navigation.py` | Module switching |
| `desktop/main_window.py` | App shell, sidebar, module wiring |
| `desktop/shared/theme.py` | Design tokens and sizing |
| `desktop/shared/widgets/` | Reusable UI components (buttons, cards, toasts) |
| `desktop/shared/locale.py` | Locale-aware formatting |

---

## Entry Points

| File | Role |
|------|------|
| `desktop/app.py` | Application bootstrap |
| `desktop/app/main.py` | Alternative entry |
| `desktop/main_window.py` | Authenticated shell after login |

---

## Stylist Module Complexity

The Adèle module has additional presentation helpers:

- `stylist/presentation.py` — response rendering logic
- `stylist/dto.py` — display transfer objects
- `stylist/graceful_errors.py` — client-side error UX
- `stylist/response_recovery.py` — retry partial responses
- `stylist/conversation_titles.py` — auto-title generation
- `stylist/quick_actions.py` — intent shortcut buttons

These stay in the presenter/helper layer, not in the view.

---

## Testing

Desktop tests use pytest with Qt fixtures in `tests/desktop/conftest.py`.

Coverage includes navigation, stylist chat UI, dashboard analytics, calendar module, session lifecycle, and locale formatting.

Run: `PYTHONPATH=backend:desktop pytest tests/desktop/`

---

## Related Documentation

- [`MICROFRONTENDS.md`](MICROFRONTENDS.md) — module boundaries
- [`docs/04_Architecture.md`](docs/04_Architecture.md) — full desktop architecture section
- [`docs/07_Design_System.md`](docs/07_Design_System.md) — UI tokens
