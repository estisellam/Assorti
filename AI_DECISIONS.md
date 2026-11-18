# AI Design Decisions

Key architectural choices in Assorté's AI subsystem, recorded for future contributors.

---

## 1. Deterministic Outfit Engine + LLM for Conversation

**Decision:** The LLM does not select garments. A rule-based outfit engine generates candidates; fashion intelligence evaluators score them; the LLM explains and presents results in Adèle's voice.

**Rationale:**
- Reproducible outfit recommendations across sessions
- Testable without LLM inference (680+ tests)
- Prevents hallucinated garment IDs
- LLM focuses on what it does well: natural language

**Paths:** `backend/app/ai/recommendation/rule_based_engine.py`, `backend/app/ai/services/adelle_service.py`

---

## 2. Wardrobe Index vs Filtered Context

**Decision:** The outfit engine reads the complete wardrobe via `WardrobeIndex`; the LLM prompt receives a filtered subset (~24 items) via `WardrobeContextBuilder`.

**Rationale:** Early versions filtered the same list for both engine and LLM, causing false "no valid combination" failures when shoes existed but were excluded from the prompt filter.

**Documented in:** `docs/15_Outfit_Engine_Phase1.md`

---

## 3. Rule-Based Intent Detection

**Decision:** Intent routing uses keyword patterns and explicit client hints, not LLM classification.

**Rationale:**
- Zero latency overhead before pipeline dispatch
- Deterministic routing for regression testing
- Client quick actions pass explicit intents

**Constraint:** Changes to `intent_detector.py` or `outfit_intent_patterns.py` must not break conversation routing. Test: `tests/ai/test_intent_detector.py`.

---

## 4. Ollama as Local LLM Gateway

**Decision:** Use Ollama HTTP API via `OllamaGateway`, not cloud LLM providers.

**Rationale:**
- Privacy: wardrobe data stays local
- No API key dependency for development
- Configurable model (`llama3.2` default)
- Same gateway interface allows future provider swap

**Path:** `backend/app/ai/gateway/ollama_gateway.py`

---

## 5. Structured JSON Responses

**Decision:** Adèle returns structured JSON (`AdelleStructuredResponse`) validated by `ResponseValidator`, not free-form text.

**Rationale:**
- Desktop UI renders outfit cards, diagnostics, and actions reliably
- Validation catches malformed LLM output with retry/fallback
- Caption grounding ensures text references real garment names

---

## 6. Modular Fashion Intelligence Evaluators

**Decision:** Scoring uses a registry of independent evaluators (color, occasion, proportion, texture, etc.) with a weight engine.

**Rationale:**
- Each evaluator is unit-testable
- Weights adjust by occasion and style profile
- New fashion rules add evaluators without changing the engine core

**Path:** `backend/app/ai/fashion_intelligence/`

---

## 7. RAG with Intent-Scoped Collections

**Decision:** Knowledge retrieval filters document collections by detected intent.

**Rationale:** Outfit prompts need occasion/color docs; wardrobe analysis needs balance docs. Reduces noise in the LLM context window.

**Settings:** `RAG_TOP_K=5`, `RAG_TOP_K_OUTFIT=2` (smaller for outfit prompts to leave room for wardrobe context).

---

## 8. Fail-Safe Event Store

**Decision:** Domain events are appended asynchronously with fail-safe error handling — event failures never block user operations.

**Rationale:** Audit logging is valuable but must not degrade UX reliability.

---

## 9. Outfit Refinement as Pattern Matching

**Decision:** Follow-up requests ("more bold", "swap shoes") are parsed by regex patterns in `outfit_refinement.py`, not re-classified by intent detector.

**Rationale:** Refinement is a continuation of the outfit flow, not a new intent. The state machine in `outfit_request_state.py` tracks multi-turn building.

**Constraint:** Must not break. Test: `tests/ai/test_outfit_refinement.py`.

---

## 10. Low Temperature, Capped Output

**Decision:** `ADELLE_TEMPERATURE=0.35`, `ADELLE_MAX_OUTPUT_TOKENS=256`.

**Rationale:** Consistent, concise stylist responses. Structured JSON fits in 256 tokens. Higher temperature increases formatting errors.

---

## Related Documentation

- [`AI_ARCHITECTURE.md`](AI_ARCHITECTURE.md) — pipeline overview
- [`PROMPTS.md`](PROMPTS.md) — prompt system
- [`docs/10_AI_Context.md`](docs/10_AI_Context.md) — AI development rules
- [`docs/PIV/AIReview.md`](docs/PIV/AIReview.md) — AI review notes
