# Part D — Features, Testing, Deployment (Chapters 30–37)

Desktop modules under `desktop/modules/{dashboard,wardrobe,outfits,calendar,analytics,profile,stylist,auth}`. Backend APIs under `backend/app/api/*` and conversations router.

---

# Chapter 30 — Dashboard (Overview)

## Files
- `desktop/modules/dashboard/view.py` — editorial hero, wardrobe categories, recent items, right rail  
- `presenter.py` — `QThread` section loaders  
- `model.py` — API fetches  
- Backend analytics via wardrobe analytics + clothing/outfit lists

## Runtime (simplified)
```text
MainWindow._create_dashboard
 → DashboardPresenter.load (background workers)
 → Model HTTP GETs
 → View setters (hero, categories, recent, inspiration, calendar peek)
```

## UI notes for defense
Quiet Luxury hero; category strip navigates to wardrobe with filter; CTA buttons navigate to wardrobe/outfits/stylist.

---

# Chapter 31 — Wardrobe

## Files
`view.py`, `presenter.py`, `model.py`; API `clothing_items.py` + categories.

## Filters (implemented)
Category, season, occasion, color, favorites, sort — `current_filters()` → model `list_items` → query params `category`, `season`, `occasion`, `color`, `favorites_only`, `sort`.

## Known fixed bug (own it)
Responsive layout previously omitted `_color_field` from grid → orphaned widget stole clicks. Fixed by including color in `_sync_filters_layout`. Category selection preserved across reload in `set_categories`.

## Flow — add clothing
```text
Add dialog → Presenter → Model.create_item → POST /clothing-items
 optional image upload command
 → ClothingItemService (+ event store / analysis hooks as implemented)
 → reload list
```

---

# Chapter 32 — Outfits

## Files
`desktop/modules/outfits/*`; API `outfits.py`; services/repos; ES for outfit aggregate.

## Capabilities
Create/edit/delete/duplicate UI actions; favorite toggle; pieces via `OutfitItem`.

## Flow — create outfit
```text
UI → POST /outfits (CreateOutfitCommand)
 → OutfitService / aggregate save + projection
 → response → grid refresh
```

---

# Chapter 33 — Calendar

## Files
`desktop/modules/calendar/view.py`, `event_dialog.py`, `presenter.py` (threaded), `model.py`; API `calendar_events.py`.

## Model
`CalendarEvent` links `user_id`, optional `outfit_id`, times, occasion fields.

## Flow
```text
NEW EVENT dialog → CreateCalendarEventCommand → CalendarEventService → repo
List → GetCalendarEventsQuery
VIEW OUTFIT → navigate outfits / open outfit
```

**SQL Server note:** `user_id` FK NO ACTION vs cascade path limits; ORM passive_deletes accordingly.

---

# Chapter 34 — Analytics (Insights)

## Files
`desktop/modules/analytics/view.py`, `chart_widgets.py`, `presenter.py`, `model.py`, `analytics.py` snapshot builder; API `wardrobe_analytics.py`.

## Charts (QtCharts)
Pie (categories), horizontal bars (colors), bar (seasons), line (growth) — embedded in page.

## Fixed defects to mention
1. Parentless loading `QFrame` → extra window — now parented in view layout.  
2. `QChart.setMargins` requires `QMargins` object.

## Flow
```text
AnalyticsPresenter workers → clothing + outfits + /wardrobe/analytics
 → build_wardrobe_analytics_snapshot
 → WardrobeAnalyticsPanel.set_snapshot
```

---

# Chapter 35 — Profile

## Files
`desktop/modules/profile/*`; auth profile/password/avatar endpoints.

## Flow — update profile
```text
ProfilePresenter → PUT/PATCH profile command → AuthService.update_profile
 → UserRepository → sidebar refresh callback on MainWindow
```

Avatar upload/delete via multipart commands.

---

# Chapter 36 — Testing

## Layout
| Suite | Focus |
|-------|--------|
| `tests/ai/` | Adèle, conversation repo, RAG pieces |
| `tests/cqrs/` | Dispatchers + **API CQRS coverage** |
| `tests/database/` | Dual DB helpers + conversation list Azure compile/live |
| `tests/desktop/` | Qt offscreen UI regressions (filters, layout, stylist, …) |
| `tests/events/` | Event sourcing |
| `tests/services/` | Service unit tests |

## Defense value
Point to a test that locks a production bug (conversation GROUP BY; wardrobe filter overlay; CQRS route discipline).

**Run examples:**
```bash
PYTHONPATH=backend:desktop python -m pytest tests/cqrs tests/desktop/test_wardrobe_filters.py -q
```

---

# Chapter 37 — Deployment

## Local (as coded/docs + compose)
1. `.env` from `.env.example`  
2. `pip install -r requirements.txt`  
3. `alembic upgrade head`  
4. `docker compose up -d ollama` + pull `llama3.2` / `nomic-embed-text`  
5. `uvicorn app.main:app` with `PYTHONPATH=backend`  
6. `PYTHONPATH=desktop python desktop/app.py`

## Azure SQL
Set `DATABASE_URL=mssql+pyodbc://…`; ODBC Driver 18; run migrations; optional `migrate_sqlite_to_azure.py`; `verify_cloud_database.py`.

## Packaging note
`desktop/assorte.spec` exists for PyInstaller-style packaging — mention as packaging support, verify before claiming production installers.

---

## Feature flow cheat card

| Feature | Desktop | API | Service |
|---------|---------|-----|---------|
| Login | auth MVP | POST `/auth/login` | AuthService |
| Wardrobe list | wardrobe MVP | GET `/clothing-items` | ClothingItemService via CQRS |
| Insights | analytics MVP | GET `/wardrobe/analytics` | analytics handler |
| Chat | stylist MVP | POST `.../messages` | AdelleService |
| Calendar | calendar MVP | `/calendar-events` | CalendarEventService |

---

## Part D checklist
- [ ] Trace one feature you demo end-to-end without notes  
- [ ] Name the tests that protect Azure + filters + CQRS  
- [ ] State deployment prerequisites (Python, Ollama, ODBC if Azure)  
