# AI Architecture

Assorté's AI stylist **Adèle** combines a **deterministic outfit engine** with an **LLM for conversation and explanation**. The LLM does not choose garments; it presents engine output in Adèle's voice.

---

## High-Level Pipeline

```
User message
    ↓
IntentDetector (rule-based)
    ↓
WardrobeContextBuilder + OutfitWardrobeProvider
    ↓
KnowledgeRetriever (RAG)
    ↓
[Outfit path]  OutfitCandidateEngine → FashionIntelligenceEngine → RenderableOutfitResolver
    ↓
PromptBuilder + PromptRegistry
    ↓
OllamaGateway (LLM completion)
    ↓
ResponseValidator → ResponseEnricher
    ↓
Structured JSON response → Desktop UI
```

**Orchestrator:** `backend/app/ai/services/adelle_service.py`

---

## Ollama Gateway

| Setting | Default | Purpose |
|---------|---------|---------|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama HTTP endpoint |
| `OLLAMA_MODEL` | `llama3.2` | Chat completion model |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | RAG embeddings |
| `OLLAMA_NUM_CTX` | `8192` | Context window |
| `ADELLE_TEMPERATURE` | `0.35` | Response creativity |
| `ADELLE_MAX_OUTPUT_TOKENS` | `256` | Output cap |

**Implementation:** `backend/app/ai/gateway/ollama_gateway.py`  
**Contract:** `backend/app/ai/gateway/base.py` (`LLMGateway` protocol)

Errors map to typed exceptions: `LLMConnectionError`, `LLMTimeoutError`, `LLMResponseError`.

---

## Intent Detection

Rule-based detector with explicit client hints, metadata, and keyword patterns.

| Intent | Routing |
|--------|---------|
| `outfit_recommendation` | Outfit engine + outfit prompt |
| `wardrobe_analysis` | Wardrobe advisors + analysis prompt |
| `shopping_recommendation` | Shopping advisor + shopping prompt |
| `item_evaluation` | Item compatibility advisor + evaluation prompt |
| `style_question` | Style Q&A prompt |

**Paths:** `backend/app/ai/services/intent_detector.py`, `backend/app/ai/schemas/intent.py`

Outfit-specific patterns live in `backend/app/ai/recommendation/outfit_intent_patterns.py`.

---

## Outfit Engine Phases

Documented in `docs/15_Outfit_Engine_Phase1.md` through `docs/20_Outfit_Engine_Phase5.md`.

| Phase | Focus | Key modules |
|-------|-------|-------------|
| 1 | Wardrobe index substrate | `wardrobe_index/` |
| 2 | Engine buckets and scoring | `recommendation/engine_buckets.py`, `rule_based_engine.py` |
| 3 | Slot engine and completion | `outfit_slot_engine.py`, `outfit_completion.py` |
| 3b | Refinement and follow-up | `outfit_refinement.py`, `outfit_request_state.py` |
| 4 | Fashion reasoning agent (optional LLM layer) | `fashion_reasoning/` |
| 5 | Wardrobe intelligence and goals | `wardrobe_intelligence/` |

### Core Components

| Component | Path | Role |
|-----------|------|------|
| Wardrobe index | `backend/app/ai/wardrobe_index/` | Full wardrobe for engine (uncapped) |
| Candidate engine | `backend/app/ai/recommendation/rule_based_engine.py` | Generate ranked outfit candidates |
| Fashion intelligence | `backend/app/ai/fashion_intelligence/` | Multi-dimensional evaluator scoring |
| Slot engine | `backend/app/ai/recommendation/outfit_slot_engine.py` | Fill missing outfit slots |
| Refinement | `backend/app/ai/recommendation/outfit_refinement.py` | Parse "more bold", "swap shoes", etc. |
| State machine | `backend/app/ai/recommendation/outfit_request_state.py` | Multi-turn outfit building |
| Renderable resolver | `backend/app/ai/recommendation/renderable_outfit_resolver.py` | Map IDs to display payloads |

### Wardrobe Context Split

- **Engine:** uses complete `WardrobeIndex` via `OutfitWardrobeProvider`
- **LLM prompt:** uses filtered `WardrobeContext` (~24 items) via `WardrobeContextBuilder`

This separation prevents false "no valid combination" failures when shoes exist but are filtered from the prompt.

---

## Fashion Intelligence

Modular evaluators registered in `backend/app/ai/fashion_intelligence/registry.py`:

- Color theory, occasion, outfit balance, proportion, season, style theory, texture, versatility, user preference

Weighted scoring via `WeightEngine` with occasion/style profiles.

**Engine:** `backend/app/ai/fashion_intelligence/engine.py` (`OutfitFashionIntelligenceEngine`)

Structured fashion knowledge JSON lives in `backend/app/ai/fashion_knowledge/data/`.

---

## RAG (Retrieval-Augmented Generation)

See [`RAG.md`](RAG.md) for detail.

- **Documents:** 28 markdown files in `backend/app/ai/knowledge/documents/`
- **Ingester:** `KnowledgeDocumentIngester` chunks and indexes documents
- **Embeddings:** `EmbeddingService` via Ollama
- **Store:** `LocalVectorStore` persisted to `database/rag_vectors.json`
- **Retriever:** `KnowledgeRetriever` with intent-scoped collections

Settings: `RAG_TOP_K=5`, `RAG_TOP_K_OUTFIT=2`.

---

## Persona and Safety

- Adèle identity: `backend/app/ai/persona/adele_laurent.py`
- Conversation context analysis: `backend/app/ai/persona/conversation_context.py`
- Message polishing: `backend/app/ai/persona/message_polisher.py`
- Graceful errors: `backend/app/ai/persona/graceful_errors.py`
- Prompt injection guard: `backend/app/ai/security/prompt_safety.py`
- User isolation: `backend/app/ai/security/user_isolation.py`

---

## Preference Learning

`backend/app/ai/preference_learning/service.py` tracks user styling preferences from conversation signals and feeds the `UserPreferenceEvaluator`.

---

## Critical Constraints

These subsystems must remain stable across changes:

1. **Outfit engine** — candidate generation, scoring, slot completion
2. **Refinement** — pattern matching and state transitions in `outfit_refinement.py`
3. **Conversation routing** — intent detection and `AdelleService` dispatch paths

Regression coverage: `tests/ai/test_outfit_engine_regression.py`, `tests/ai/test_outfit_refinement.py`, `tests/ai/test_intent_detector.py`, `tests/ai/test_adelle_service.py`.

---

## Related Documentation

| Document | Topic |
|----------|-------|
| [`AI_DECISIONS.md`](AI_DECISIONS.md) | Design rationale |
| [`PROMPTS.md`](PROMPTS.md) | Prompt registry |
| [`docs/10_AI_Context.md`](docs/10_AI_Context.md) | AI development rules |
| [`docs/15–20_Outfit_Engine_Phase*.md`](docs/) | Phase implementation records |
