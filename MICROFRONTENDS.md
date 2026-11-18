# Desktop Modules as Bounded UI Contexts

Assorté uses the term **microfrontends** conceptually for its desktop architecture — **not** as web microfrontends (Module Federation, iframes, etc.). Each desktop module is a **bounded UI context** with its own MVP triad, stylesheet, and navigation entry.

---

## Concept

```text
┌─────────────────────────────────────────────────────┐
│                  MainWindow Shell                    │
│  ┌──────────┐  ┌─────────────────────────────────┐  │
│  │ Sidebar  │  │   Active Module (one at a time)  │  │
│  │  Nav     │  │   ┌─────────┐ ┌─────────┐       │  │
│  │          │  │   │Presenter│→│  View   │       │  │
│  │ Dashboard│  │   └────┬────┘ └─────────┘       │  │
│  │ Wardrobe │  │        ↓                         │  │
│  │ Outfits  │  │   ┌─────────┐                     │  │
│  │ Adèle    │  │   │  Model  │                     │  │
│  │ Calendar │  │   └─────────┘                     │  │
│  │ Profile  │  └─────────────────────────────────┘  │
│  └──────────┘                                        │
└─────────────────────────────────────────────────────┘
         ↓ shared: ApiClient, AuthSession, Theme
```

Each module:

- Owns its view, presenter, and model
- Can have module-specific QSS (`*.qss`)
- Is loaded lazily when the user navigates to it
- Communicates with the backend only through `ApiClient`

---

## Module Boundaries

| Module | Bounded context | Backend dependencies |
|--------|-----------------|---------------------|
| **Auth** | Login, registration | `POST /auth/register`, `POST /auth/login` |
| **Dashboard** | Analytics overview | Categories, clothing items, outfits (read) |
| **Wardrobe** | Closet management | `/clothing-items`, `/categories` |
| **Outfits** | Saved looks | `/outfits` |
| **Stylist** | Adèle conversations | `/conversations`, `/conversations/{id}/messages` |
| **Calendar** | Event scheduling | `/calendar-events` |
| **Profile** | User settings | `/auth/me`, `/auth/me/password`, avatar |

Modules do **not** import each other's presenters or views directly. Shared code goes in `desktop/shared/` or `desktop/core/`.

---

## Navigation

`desktop/core/navigation.py` (`NavigationManager`) switches the active module in `desktop/main_window.py`. The shell provides:

- Sidebar with module icons
- Top bar with user info
- Toast notifications (`desktop/shared/widgets/toast.py`)

---

## Shared vs Module-Specific

| Shared (`desktop/shared/`, `desktop/core/`) | Module-specific (`desktop/modules/<name>/`) |
|---------------------------------------------|---------------------------------------------|
| Theme tokens, buttons, cards | Feature views and layouts |
| API client, auth session | Presenter business logic |
| App icon, locale formatting | Module QSS stylesheets |
| Adèle portrait widget | Chat-specific scroll and widgets |

---

## Why Not Web Microfrontends

Assorté is a **native desktop application** (PySide6). There is no browser runtime, no separate deployment per module, and no cross-origin communication. The microfrontend pattern here means:

- **Independent development** — each module can be modified without touching others
- **Clear ownership** — one MVP folder per feature
- **Testable isolation** — module tests in `tests/desktop/test_<module>_*.py`

---

## Adding a New Module

1. Create `desktop/modules/<name>/` with `model.py`, `view.py`, `presenter.py`
2. Register in `desktop/main_window.py` navigation
3. Add sidebar entry and icon in shell QSS
4. Add tests under `tests/desktop/`

Do not place business logic in views or cross-import between modules.

---

## Related Documentation

- [`MVP.md`](MVP.md) — presenter pattern detail
- [`ARCHITECTURE.md`](ARCHITECTURE.md) — system overview
- [`FEATURES.md`](FEATURES.md) — implemented module features
