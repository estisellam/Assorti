# AI Review (PIV)

| Field | Value |
|-------|-------|
| Review Date | 2026-07-29 |
| Reviewer | Architecture review (PIV) |

Assessment of Assorté's AI subsystem against design goals and production readiness.

---

## Design Goal Compliance

| Goal | Assessment |
|------|------------|
| Adèle selects from user's real wardrobe | ✅ Deterministic engine; LLM presents only |
| Conversational, elegant persona | ✅ Persona module, message polisher, expressions |
| Testable without live LLM | ✅ 70+ AI test files with mocks |
| Local privacy | ✅ Ollama gateway, no cloud LLM dependency |
| Multi-intent routing | ✅ 5 intents with dedicated prompts |
| Multi-turn outfit building | ✅ State machine + refinement patterns |

---

## Pipeline Assessment

### Intent Detection — Strong

Rule-based detection is fast, deterministic, and well-tested. Explicit client hints from quick actions bypass ambiguity.

**Risk:** New user phrasing may miss keyword patterns. Mitigation: quick actions pass explicit intents; patterns are extensible in `intent_detector.py`.

### Outfit Engine — Strong

Five phases of iterative development produced a robust engine with wardrobe index, bucket taxonomy, slot completion, fashion intelligence scoring, and refinement.

**Risk:** `AdelleService` orchestrator is large. Mitigation: subsystems are independently tested; extraction can happen incrementally.

### RAG — Adequate for MVP

28 knowledge documents with local JSON vector store. Intent-scoped retrieval works for current scale.

**Risk:** JSON file store won't scale to large document sets. Mitigation: acceptable for MVP; interface supports store swap.

### LLM Layer — Adequate

Ollama with low temperature and capped tokens. Structured JSON validation with retry and graceful fallback.

**Risk:** Model quality depends on local Ollama setup. Mitigation: response validator and graceful errors prevent crashes.

---

## Critical Constraint Status

| Constraint | Verdict | Evidence |
|------------|---------|----------|
| Outfit engine must not break | ✅ Pass | Regression test suite |
| Refinement must not break | ✅ Pass | 8+ refinement tests |
| Conversation routing must not break | ✅ Pass | Intent detector + adelle service tests |

---

## Recommendations

### Keep

- Deterministic engine + LLM presentation split
- Wardrobe index / context separation
- Rule-based intent detection
- Structured JSON response contract
- Fail-safe event store

### Improve (Non-Blocking)

1. Complete conversation event store wiring
2. Add optional CI step with Ollama for integration smoke test
3. Extract outfit pipeline sub-handler from `AdelleService` when next major AI feature is added
4. Document quick-action → intent mapping for desktop team

### Do Not Change Without Regression Tests

- `outfit_refinement.py` pattern tables
- `outfit_intent_patterns.py` generation detection
- `outfit_request_state.py` state transitions
- `RuleBasedOutfitCandidateEngine` bucket logic

---

## Verdict

AI subsystem is **production-ready for MVP**. Architecture decisions are sound, test coverage is strong, and critical paths have regression protection.

---

## Related Documentation

- [`AI_ARCHITECTURE.md`](../../AI_ARCHITECTURE.md)
- [`AI_DECISIONS.md`](../../AI_DECISIONS.md)
- [`docs/PIV/ArchitectureReview.md`](ArchitectureReview.md)
