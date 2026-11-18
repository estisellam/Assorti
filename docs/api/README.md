# API Documentation Index

REST API documentation for Assorté.

## Root Documents

| Document | Description |
|----------|-------------|
| [`API.md`](../../API.md) | Route reference (implemented endpoints) |

## Detailed Specifications

| Document | Description |
|----------|-------------|
| [`docs/06_API_Specification.md`](../06_API_Specification.md) | Full API specification |

## Router Locations

| Router | Path |
|--------|------|
| Auth | `backend/app/api/auth.py` |
| Categories | `backend/app/api/categories.py` |
| Clothing items | `backend/app/api/clothing_items.py` |
| Outfits | `backend/app/api/outfits.py` |
| Calendar events | `backend/app/api/calendar_events.py` |
| Conversations (Adèle) | `backend/app/ai/routers/conversations.py` |
| Health | `backend/app/main.py` |

## Base URL

Development: `http://127.0.0.1:8000/api/v1`

Configured via `API_BASE_URL` in `.env` for the desktop client.
