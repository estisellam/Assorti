# Product Requirements Document (PIV)

| Field | Value |
|-------|-------|
| Product | Assorté |
| Version | MVP 1.0 |
| Status | Implemented |
| Last Updated | 2026-07-29 |

This PRD reflects **what exists in the codebase**, not planned future features.

---

## Vision

Assorté is a luxury desktop wardrobe application with **Adèle**, an AI stylist that helps users organize their closet, build outfits, and make confident style decisions.

**Slogan:** Style. Organize. Inspire.

---

## Implemented User Capabilities

### 1. Authentication and Profile

- Register, login, JWT session
- Edit profile, change password, upload/remove avatar
- Desktop login and registration screens

### 2. Wardrobe Management

- Add, edit, delete clothing items with photos
- Assign categories (system defaults + custom)
- Filter by category, color, season, occasion, favorites
- Structured fashion metadata for AI analysis
- Favorite items

### 3. Outfit Management

- Create, edit, delete saved outfits
- Compose outfits from wardrobe items
- Filter by season, occasion, favorites
- Store Adèle-generated outfit metadata

### 4. Adèle — AI Stylist

- Persistent multi-turn conversations
- Outfit recommendations from user's actual wardrobe (deterministic engine)
- Wardrobe analysis (category balance, gaps, color distribution)
- Shopping recommendations (gap-based priorities)
- Item evaluation (compatibility with existing wardrobe)
- Style Q&A (pairing, occasion, styling advice)
- Outfit refinement ("more bold", "swap shoes", "different look")
- Quick action shortcuts from desktop UI
- Structured responses with outfit cards

### 5. Calendar

- Schedule events with optional linked outfits
- View upcoming events
- Desktop calendar module

### 6. Dashboard

- Wardrobe and outfit count summaries
- Category, season, color distribution charts
- Wardrobe growth and outfit history trends
- Favorite item breakdown
- Daily inspiration widget

### 7. Event Sourcing (Backend)

- Append-only versioned Event Store as source of truth for ClothingItem and Outfit
- Aggregate reconstruction, optimistic concurrency, projections, and replay
- Existing API/UI continue to read projected tables

---

## Non-Functional Requirements (Met)

| Requirement | Implementation |
|-------------|----------------|
| Desktop native UI | PySide6 MVP modules |
| Local AI privacy | Ollama gateway |
| Testable outfit logic | Deterministic engine, 680+ tests |
| Layered backend | api → services → repositories |
| Database portability | SQLite dev, SQL Server prod |
| Graceful AI failures | Persona graceful errors, response recovery |

---

## Out of Scope (Not Implemented)

- Weather-aware recommendations
- Wear-frequency tracking
- Mobile or web client
- Cloud LLM providers
- Docker deployment of the full app stack (Ollama only in Compose)

---

## Critical Constraints

These capabilities must remain stable:

1. **Outfit engine** — deterministic garment selection and scoring
2. **Outfit refinement** — multi-turn look modification
3. **Conversation routing** — intent detection and pipeline dispatch

---

## Related Documentation

- [`FEATURES.md`](../../FEATURES.md) — feature inventory
- [`docs/02_PRD.md`](../02_PRD.md) — original planning PRD
- [`docs/03_SRS.md`](../03_SRS.md) — software requirements
