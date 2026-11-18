# Outfit Engine Phase 3b — Deterministic Preference Learning

## Status

Implemented. The Fashion Intelligence Engine now consumes a structured, confidence-based `UserPreferenceProfile` through the existing `UserPreferenceEvaluator`.

## Problem

User preferences existed as flat lists and placeholder learned-preference scaffolding. There was no deterministic aggregation of explicit and implicit behaviour, no confidence metadata, and personalization reasoning was not surfaced in outfit explanations.

## Solution

```
Wardrobe + outfit + conversation signals
      ↓
PreferenceLearningService
      ↓
UserPreferenceProfile
      ↓
UserPreferenceEvaluator (personalization dimension)
      ↓
OutfitExplanation.preference_notes
      ↓
Adèle (presentation only)
```

## New modules

| Module | Responsibility |
|--------|----------------|
| `preference_learning/schemas.py` | `PreferenceSignal`, `UserPreferenceProfile` |
| `preference_learning/service.py` | `PreferenceLearningService` — deterministic aggregation |
| `services/preference_learning_provider.py` | Repository-backed profile builder |

## Profile fields

Each learned preference carries:

- `confidence`
- `evidence_count`
- `last_updated`

Supported preference categories include favorite/disliked colors, shoe categories, accessories, silhouettes, fabrics, style profiles, color harmonies, and scalar preferences for creativity, boldness, layering, and formality.

Recent behaviour gradually outweighs older signals through exponential recency decay (90-day half-life).

## Learning sources

| Source | Signal type |
|--------|-------------|
| `User.style_preferences` | Explicit stored preferences |
| Favorite/saved outfits | Implicit positive combinations |
| Favorite garments | Implicit garment affinity |
| Conversation feedback | Explicit natural-language preferences |
| Repeated outfit selections | Frequently selected garment IDs |
| Refinement/rejection language | Frequently rejected garment IDs |

## Engine integration

- `CandidateEvaluationContext.user_preference_profile` feeds the existing `UserPreferenceEvaluator`
- Personalization remains the `personalization` scoring dimension — no parallel scoring system
- Fashion correctness remains primary via existing dimension weights and the composite ranker

## Explainability

- `UserPreferenceEvaluator` emits grounded preference explanations
- `OutfitExplanation.preference_notes` surfaces them for diagnostics and narrative seed fallback
- Preference influence is engine-owned; Adèle rewrites seeded reasoning only

## Decision trace

`OutfitExplanation.decision_trace` adds lightweight debugging metadata:

- Winning and runner-up quality scores
- Applied weight profile
- Knowledge/evaluator modules used
- Candidates evaluated
- Personalization dimension score

This section is diagnostic only and is not intended for user-facing copy.

## Backward compatibility

- `PlaceholderLearnedPreferencesProvider` still returns empty learned preferences
- Flat `favorite_colors` / `favorite_styles` lists remain supported when no profile is available
- `LearnedPreferencesContext` is still populated via `PreferenceLearningService.to_learned_context()`

## Tests

- `tests/ai/test_preference_learning.py`
- Existing explanation and intelligence tests remain valid with optional new fields
