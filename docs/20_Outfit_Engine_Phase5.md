# Outfit Engine Phase 5 — Wardrobe Intelligence & Goal-Oriented Styling

## Status

Implemented. Assorti now analyzes the complete wardrobe deterministically and uses long-term styling goals as additional Fashion Intelligence context.

## Problem

Fashion intelligence understood professional rules and user preferences, but not the wardrobe inventory itself or the user's long-term styling goals. Recommendations could not explain why a piece increased versatility or supported a capsule-building objective.

## Solution

```
Complete WardrobeIndex
      ↓
WardrobeIntelligenceService
      ↓
WardrobeAnalysis + GoalProfile
      ↓
CandidateEvaluationContext
      ↓
VersatilityEvaluator + UserPreferenceEvaluator
      ↓
OutfitExplanation (wardrobe_notes + goal_notes)
      ↓
Adèle (presentation only)
```

## Part 1 — Wardrobe Intelligence

### New modules

| Module | Responsibility |
|--------|----------------|
| `wardrobe_intelligence/schemas.py` | `WardrobeAnalysis`, `WardrobeGap`, `ShoppingPriority`, `WardrobeInsight`, `GoalProfile` |
| `wardrobe_intelligence/service.py` | `WardrobeIntelligenceService` — deterministic index analysis |
| `wardrobe_intelligence/goal_effects.py` | Goal scoring helpers reused by evaluators |

### Analyses produced

- Category distribution by engine bucket
- Color distribution and neutral/light palette observations
- Season and occasion coverage
- Wardrobe balance (colour concentration, layering, accessories)
- Gaps derived from dress-code knowledge and balance heuristics
- Underused garment opportunities based on pairing counts
- Shopping priorities with deterministic impact explanations

All analysis uses the complete `WardrobeIndex` and fashion knowledge JSON — no LLM reasoning.

## Part 2 — Goal-Oriented Styling

Supported goals:

| Goal | Primary effect |
|------|----------------|
| Build Capsule Wardrobe | Neutral, interchangeable combinations via versatility scoring |
| Dress More Professionally | Blazers, loafers, structured silhouettes via personalization scoring |
| Look Taller | Low-contrast palettes and vertical lines via personalization scoring |
| Minimize Shopping | Reuse versatile owned garments via versatility scoring |
| Travel Light | Fewer combinable pieces and travel-friendly fabrics via versatility scoring |

Goals are stored in `User.style_preferences` (`wardrobe_goals`, `wardrobe_goal`) or detected from natural-language requests. They influence scoring modestly through existing evaluators — fashion correctness remains primary.

## Engine integration

- `CandidateEvaluationContext.wardrobe_analysis`
- `CandidateEvaluationContext.goal_profile`
- `VersatilityEvaluator` consumes wardrobe analysis and travel/capsule/minimize-shopping goals
- `UserPreferenceEvaluator` consumes professional and look-taller goals
- `OutfitExplanation.wardrobe_notes` and `goal_notes` surface grounded reasoning

## Explainability examples

Engine-owned notes (Adèle rewrites only):

- *"This outfit supports your goal of building a capsule wardrobe with neutral, interchangeable pieces."*
- *"This blazer was selected because it increases wardrobe versatility and addresses a layering gap."*
- *"This recommendation avoids purchasing additional garments by reusing versatile wardrobe pieces."*

## Backward compatibility

- Empty wardrobes return an empty `WardrobeAnalysis`
- Users without goals behave exactly as before
- Existing `WardrobeGapAnalyzer` and `WardrobeAuditService` remain available for wardrobe/shopping intents

## Tests

`tests/ai/test_wardrobe_intelligence.py` covers:

- Category/color analysis
- Gap and shopping priority generation
- Underused garment detection
- Goal parsing and message extraction
- Goal-aware evaluator scoring
- Explanation wardrobe/goal note integration
