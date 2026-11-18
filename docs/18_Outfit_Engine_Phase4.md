# Outfit Engine Phase 4 — Structured Outfit Explanation

## Status

Implemented. Every outfit recommendation with fashion intelligence evaluation now produces a structured `OutfitExplanation` that Adèle rewrites — she does not reconstruct reasoning.

## Problem

Outfit captions were assembled from several overlapping sources: `wardrobe_decision_explainer`, color enrichment helpers, and partial deterministic reasoning. The LLM could infer styling logic that was not grounded in engine decisions.

## Solution

```
Fashion Intelligence evaluation reports
      ↓
OutfitExplanationBuilder (deterministic)
      ↓
OutfitExplanation (structured)
      ↓
StylistBrief.outfit_explanation + narrative_seeds
      ↓
Adèle LLM (presentation only — rewrite seeds in voice)
```

## New modules

| Module | Responsibility |
|--------|----------------|
| `fashion_intelligence/explanation_schemas.py` | `OutfitExplanation`, `SelectedGarmentExplanation`, `RejectedAlternative` |
| `fashion_intelligence/explanation_builder.py` | `OutfitExplanationBuilder` — derives explanation from evaluator outputs |

## Explanation structure

`OutfitExplanation` includes:

- **selected_garments** — per-item reasons mapped from evaluator modules by engine bucket
- **applied_fashion_principles** — deduplicated principles from the winning report
- **dimension_scores** — full `DimensionScores` from the winning candidate
- **color_harmony_notes / style_notes / occasion_notes / layering_notes / texture_notes** — grouped module outputs
- **compromises** — engine compromise tags and low-dimension trade-offs
- **rejected_alternatives** — top non-winning candidates with dimension-based rejection reasons
- **narrative_seeds** — short deterministic fragments for Adèle to rewrite

## Grounding rules

1. Garment reasons are built only from `selected_outfit_items`.
2. Principles come only from `FashionEvaluationReport.applied_principles` and module results.
3. Narrative seeds reference selected garment names and evaluator module outputs — no invented reasoning.
4. When `outfit_explanation` is present, `wardrobe_decision_explainer` is skipped.

## Integration

| Location | Change |
|----------|--------|
| `fashion_intelligence/selection.py` | `OutfitSelectionContext` carries candidates, briefs, and reports for explanation |
| `AdelleService._select_outfit_with_reasoning()` | Returns selection context alongside winner and reasoning |
| `AdelleService` outfit path | Builds `OutfitExplanation` after selection; populates `StylistBrief` |
| `StylistBrief` | New `outfit_explanation` field |
| `PromptBuilder` compact mode | Includes `outfit_explanation` in stylist brief payload |
| `prompts/outfit.py` | Rules require rewriting `narrative_seeds` only — no invented reasoning |

## Backward compatibility

When fashion intelligence reports are unavailable (single candidate, engine-only path, or LLM reasoning fallback without reports), the pipeline falls back to `wardrobe_decision_explainer` and existing brief fields.

## Long-term direction

The architecture supports eventual 100% fashion-intelligence ranking:

```
Candidate Search → Fashion Intelligence Evaluation → Quality Ranking → OutfitExplanationBuilder → Adèle
```

The composite ranker (75% intelligence / 25% engine) remains a transition step. Explanation building is independent of ranking weights.

## Tests

`tests/ai/test_outfit_explanation_builder.py` covers:

- Structured explanation from evaluation reports
- Grounded narrative seeds (selected garments only)
- Rejected alternatives with dimension-based reasons
- Compromise detection for low dimension scores
- Formality seeds from occasion evaluator output
