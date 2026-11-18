# Outfit Engine Phase 3 — Fashion Intelligence Ranking

## Status

Implemented. The outfit engine now ranks candidates with fashion intelligence as the primary decision layer.

## Problem

Candidate selection used a hybrid of heuristic engine scores and optional LLM reasoning. Professional fashion knowledge JSON existed but mostly fed the reasoning LLM, not deterministic evaluators. Intelligence and engine scores competed without a unified quality model.

## Solution

```
Engine candidates
      ↓
Fashion intelligence evaluation (evaluators + knowledge)
      ↓
OutfitQualityRanker (75% intelligence / 25% engine)
      ↓
Deterministic winner selection
      ↓
LLM presentation only
```

## New modules

| Module | Responsibility |
|--------|----------------|
| `fashion_intelligence/knowledge_support.py` | Retrieve and attach `FashionKnowledgeBundle` to evaluation context |
| `fashion_intelligence/ranking.py` | `OutfitQualityRanker` — composite quality score |
| `fashion_intelligence/selection.py` | `resolve_outfit_selection()` — deterministic winner index |

## Evaluator enhancements

Evaluators consume `CandidateEvaluationContext.fashion_knowledge`:

| Evaluator | Knowledge used |
|-----------|----------------|
| `OccasionEvaluator` | Structured dress codes (`forbidden_garments`, `acceptable_garments`) |
| `StyleTheoryEvaluator` | Style profile knowledge (`typical_colors`, `core_principles`) |
| `ColorTheoryEvaluator` | Japanese color harmony when `japanese_color_mode=True` |
| `TextureEvaluator` | Fabric seasons and texture pairings |

No new evaluator classes were added — existing modules were extended.

## Selection change

`AdelleService._select_outfit_with_reasoning()` now:

1. Builds candidate briefs from the complete wardrobe index when available
2. Enriches evaluation context with professional fashion knowledge
3. Evaluates all candidates with `OutfitFashionIntelligenceEngine`
4. Selects the winner with `resolve_outfit_selection()` (ranker)
5. Falls back to the reasoning LLM **only when no evaluation reports exist**

The LLM no longer chooses garments when intelligence reports are available.

## Weight profiles

`WeightEngine.resolve_profile()` now includes style-aware base profiles for:

- `quiet_luxury`
- `old_money`
- `minimalist`
- `classic`

Personalization remains capped at 6% in these profiles.

## Scoring formula

```
quality_score = (intelligence_score × 0.75) + (engine_score × 10 × 0.25)
```

Fashion correctness (intelligence dimensions) dominates; engine heuristics act as a secondary signal.

## Backward compatibility

- `should_skip_fashion_reasoning_llm()` retained for legacy callers/tests
- `AdeleFashionReasoningAgent` retained as fallback when intelligence evaluation is unavailable
- Evaluator registry unchanged — same nine modules, deeper behavior

## Tests

- `tests/ai/test_outfit_quality_ranker.py`
- `tests/ai/test_fashion_knowledge_evaluation.py`

## Not in Phase 3 scope

- `OutfitExplanationBuilder` (Phase 4)
- Preference Learning / User Style Profile / Wardrobe Intelligence (Phases 3b–3d)
- Removing `_TOP_K_PER_BUCKET` search cap
