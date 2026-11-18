# API Reference

All routes are prefixed with `/api/v1` (configurable via `API_V1_PREFIX`).

Base URL (development): `http://127.0.0.1:8000/api/v1`

Authentication: Bearer JWT token in `Authorization` header (except register/login).

---

## Health

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` | No | Server and database health |

**Router:** inline in `backend/app/main.py`

---

## Authentication

**Router:** `backend/app/api/auth.py` — prefix `/auth`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/register` | No | Register new user |
| POST | `/auth/login` | No | Login, receive JWT |
| GET | `/auth/me` | Yes | Current user profile |
| PUT | `/auth/me` | Yes | Update profile |
| PUT | `/auth/me/password` | Yes | Change password |
| POST | `/auth/me/avatar` | Yes | Upload avatar image |
| DELETE | `/auth/me/avatar` | Yes | Remove avatar |

---

## Categories

**Router:** `backend/app/api/categories.py` — prefix `/categories`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/categories` | Yes | List system + user categories |
| GET | `/categories/{category_id}` | Yes | Get category by ID |
| POST | `/categories` | Yes | Create user category |
| PUT | `/categories/{category_id}` | Yes | Update category |
| DELETE | `/categories/{category_id}` | Yes | Delete category |

---

## Clothing Items

**Router:** `backend/app/api/clothing_items.py` — prefix `/clothing-items`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/clothing-items` | Yes | List with filters (category, color, season, occasion, favorites, sort) |
| GET | `/clothing-items/{item_id}` | Yes | Get item by ID |
| POST | `/clothing-items` | Yes | Create item |
| PUT | `/clothing-items/{item_id}` | Yes | Update item |
| DELETE | `/clothing-items/{item_id}` | Yes | Delete item |
| POST | `/clothing-items/{item_id}/images` | Yes | Upload item image |
| PUT | `/clothing-items/{item_id}/fashion-metadata` | Yes | Update garment AI metadata |
| POST | `/clothing-items/{item_id}/favorite` | Yes | Toggle favorite |

---

## Wardrobe Analytics

**Router:** `backend/app/api/wardrobe_analytics.py` — prefix `/wardrobe`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/wardrobe/analytics` | Yes | Read-only dashboard analytics powered by Wardrobe Intelligence |

---

## Outfits

**Router:** `backend/app/api/outfits.py` — prefix `/outfits`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/outfits` | Yes | List with filters (season, occasion, favorites, sort) |
| GET | `/outfits/{outfit_id}` | Yes | Get outfit by ID |
| POST | `/outfits` | Yes | Create outfit |
| PUT | `/outfits/{outfit_id}` | Yes | Update outfit |
| DELETE | `/outfits/{outfit_id}` | Yes | Delete outfit |
| GET | `/outfits/{outfit_id}/items` | Yes | List outfit items |
| POST | `/outfits/{outfit_id}/items` | Yes | Add item to outfit |
| DELETE | `/outfits/{outfit_id}/items/{item_id}` | Yes | Remove item from outfit |

---

## Calendar Events

**Router:** `backend/app/api/calendar_events.py` — prefix `/calendar-events`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/calendar-events` | Yes | List events (optional `upcoming`, `limit`) |
| GET | `/calendar-events/{event_id}` | Yes | Get event by ID |
| POST | `/calendar-events` | Yes | Create event |
| PATCH | `/calendar-events/{event_id}` | Yes | Update event |
| DELETE | `/calendar-events/{event_id}` | Yes | Delete event |

---

## Adèle Conversations

**Router:** `backend/app/ai/routers/conversations.py` — prefix `/conversations`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/conversations` | Yes | List conversations (paginated) |
| POST | `/conversations` | Yes | Create conversation |
| GET | `/conversations/{conversation_id}` | Yes | Get conversation with messages |
| PATCH | `/conversations/{conversation_id}` | Yes | Rename conversation |
| DELETE | `/conversations/{conversation_id}` | Yes | Delete conversation |
| POST | `/conversations/{conversation_id}/messages` | Yes | Send message to Adèle |

The messages endpoint returns a structured `SendMessageResponse` with Adèle's reply, optional outfit cards, and diagnostics.

---

## Static Files

| Path | Description |
|------|-------------|
| `/uploads/` | Clothing item images |

Mounted in `backend/app/main.py`.

---

## Error Handling

Global handlers in `backend/app/core/exception_handlers.py`:

- `AppError` — application-level errors
- `RequestValidationError` — Pydantic validation (422)
- `HTTPException` — standard HTTP errors

---

## Router Registration

All routers are registered in `backend/app/main.py`:

```python
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(categories_router, prefix=settings.api_v1_prefix)
app.include_router(clothing_items_router, prefix=settings.api_v1_prefix)
app.include_router(outfits_router, prefix=settings.api_v1_prefix)
app.include_router(calendar_events_router, prefix=settings.api_v1_prefix)
app.include_router(conversations_router, prefix=settings.api_v1_prefix)
```

---

## Related Documentation

- [`docs/06_API_Specification.md`](docs/06_API_Specification.md) — detailed API spec
- [`DEPLOYMENT.md`](DEPLOYMENT.md) — running the backend
- Desktop client config: `API_BASE_URL` in `.env`
