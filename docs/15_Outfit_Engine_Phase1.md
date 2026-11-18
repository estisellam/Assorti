# Outfit Engine Phase 1 — Wardrobe Index

## Status

Implemented. This document records the Phase 1 architectural changes that separate the outfit engine substrate from the LLM wardrobe context.

## Problem

The outfit engine and the LLM shared a single `wardrobe_items` list inside `WardrobeContext`. That list was intentionally filtered to roughly 24 items for prompt size. Core garment buckets (especially shoes) could be missing from the engine even when they existed in the database, causing false "no valid combination" failures.

Temporary patches (`ensure_outfit_engine_coverage`, `ensure_all_footwear_in_context`) merged extra items back into the filtered context at runtime. Those patches worked but duplicated loading logic and kept two competing wardrobe sources.

## Solution

Introduce a dedicated **engine substrate**:

```
OutfitWardrobeProvider  →  WardrobeIndex (cached)  →  RuleBasedOutfitCandidateEngine
WardrobeContextBuilder  →  WardrobeContext (filtered) →  LLM prompt only
```

The engine always searches the complete wardrobe. The LLM continues to receive a compact, filtered context.

## New modules

| Module | Responsibility |
|--------|----------------|
| `app/ai/wardrobe_index/schemas.py` | `IndexedGarment`, `WardrobeIndex` |
| `app/ai/wardrobe_index/mapper.py` | `map_clothing_items()` — shared ORM → context mapping |
| `app/ai/wardrobe_index/cache.py` | `WardrobeIndexCache` — in-memory cache keyed by user + version |
| `app/ai/wardrobe_index/provider.py` | `CachedOutfitWardrobeProvider` — load, index, cache |

## Caching and invalidation

- Cache key: `(user_id, wardrobe_version_token)`
- Version token: existing `WardrobeVersionService` (item count + revision + outfit count + revision)
- Same invalidation event clears both `WardrobeContextCache` and `WardrobeIndexCache` when the wardrobe changes
- No full wardrobe scan on every message when the version token is unchanged

## Engine refactor

`RuleBasedOutfitCandidateEngine` accepts an optional `wardrobe_index: WardrobeIndex | None`.

- When provided: `_resolve_engine_items()` uses `wardrobe_index.all_items()` and `wardrobe_index.total_items` for diagnostics
- When omitted: falls back to `_unique_items(wardrobe_context)` for backward compatibility in unit tests and legacy callers

`OutfitCandidateEngine` protocol updated with the same optional parameter.

## Service wiring

- `CachedOutfitWardrobeProvider` registered in `app/core/dependencies.py`
- `AdelleService` loads the index before outfit selection and slot completion
- `ensure_outfit_engine_coverage()` removed from the outfit recommendation hot path
- `ensure_all_footwear_in_context()` retained only as a fallback when the provider is unavailable (e.g. tests without DI)

## Deprecated (kept for compatibility)

| Method | Status |
|--------|--------|
| `WardrobeContextBuilder.ensure_outfit_engine_coverage()` | Deprecated — use `OutfitWardrobeProvider` |
| `WardrobeContextBuilder.ensure_all_footwear_in_context()` | Deprecated — use `OutfitWardrobeProvider` |

## Repository change

`ClothingItemRepository.list_all_by_user()` loads every owned garment for index building (no artificial cap).

## What did not change (Phase 1 scope)

- LLM context filtering (`_filter_relevant_items_balanced`) — unchanged
- Engine bucket taxonomy — unchanged (accessory expansion is Phase 2)
- Fashion Intelligence evaluators — unchanged
- Preference Learning — not started
- Top-K per bucket cap inside the engine — unchanged

## Tests

- `tests/ai/test_wardrobe_index.py` — provider, cache, engine integration
- `tests/ai/test_complete_outfit_coverage.py` — updated to use `WardrobeIndex` instead of coverage patches
