# Outfit Engine Phase 2 — Unified Bucket Model

## Status

Implemented. Extends Phase 1 with first-class accessory buckets and a generic optional-bucket pipeline.

## Problem

Accessory garments were either:

- Classified as `"other"` and excluded from engine search, or
- Handled through slot-specific hint dictionaries (`_SLOT_CATEGORY_HINTS`) and bespoke slot logic

That created parallel classification paths and prevented accessories from participating in the same search and scoring pipeline as clothing categories.

## Solution

Introduce a single bucket taxonomy in `engine_buckets.py` and route **all** garment classification, slot matching, validation, indexing, and optional-bucket extension through it.

## Bucket taxonomy

| Bucket | Examples |
|--------|----------|
| Core | `dress`, `top`, `bottom` |
| Layering / footwear | `outer`, `shoe` |
| Accessories | `bag`, `belt`, `scarf`, `jewelry`, `hat`, `watch`, `sunglasses` |
| Fallback | `other` |

`OPTIONAL_BUCKETS` defines every non-core bucket the engine may add to a valid core outfit through one generic extension pass.

## Generic pipeline

1. **Classify** every garment with `engine_bucket(category, name)`
2. **Group** into buckets (same path for clothing and accessories)
3. **Build core candidates** (dress / top+bottom templates — unchanged structure)
4. **Extend** each accepted candidate with `_extend_candidates_with_optional_buckets()` — one function for all optional buckets
5. **Score and validate** through existing `_evaluate_candidate()` — no accessory-specific scoring path

Structural fallback enumeration uses the same `_extend_combination_with_optionals()` helper.

## Slot completion

`outfit_slot_engine.py` no longer uses per-slot category hint tables. Slot matching delegates to:

- `bucket_for_slot(slot)` → target engine bucket
- `item_matches_slot(category, name, slot)` → bucket equality (or generic accessory bucket set for legacy `"accessory"` slot)

Footwear validation uses `require_footwear=(bucket_for_slot(slot) == "shoe")` instead of a hard-coded `if slot == "shoes"` branch.

## Backward compatibility

- `category_bucket()` remains as an alias to `engine_bucket()`
- `slot_for_category(category, name=None)` now accepts optional name for accurate classification
- Legacy `"accessory"` conversation slot matches any `ACCESSORY_BUCKETS` entry

## What did not change

- Core candidate templates (dress / top+bottom combinatorics)
- `_TOP_K_PER_BUCKET` cap
- LLM wardrobe filtering
- Fashion Intelligence evaluators

## Tests

- `tests/ai/test_engine_buckets.py`
- `tests/ai/test_optional_bucket_extension.py`
