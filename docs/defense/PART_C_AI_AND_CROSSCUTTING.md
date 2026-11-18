# Part C — AI & Cross-Cutting (Chapters 20–28)

Inspected: `adelle_service.py` (constructor + `send_message`), `ollama_gateway.py`, `conversation_service.py` / repository list query, `settings` AI fields, `clothing_item_image_storage.py`, `core/exceptions` handlers via `main.py`, RAG modules under `backend/app/ai/rag/`, intent detector service.

---

# Chapter 20 — AI Architecture (map)

## Overview
AI lives under `backend/app/ai/`. HTTP entry: `ai/routers/conversations.py` (prefix `/conversations`). Desktop module: `desktop/modules/stylist/`.

## Major building blocks (implemented packages)
| Area | Path |
|------|------|
| Orchestrator | `ai/services/adelle_service.py` (~3700+ lines) |
| Conversations CRUD | `ai/services/conversation_service.py` |
| Intent | `ai/services/intent_detector.py` |
| Prompts | `ai/services/prompt_builder.py`, `ai/prompts/` |
| Wardrobe context | `ai/services/wardrobe_context_builder.py` |
| RAG | `ai/rag/` (embedding, vector_store, retriever, ingester) |
| Outfit engine | `ai/recommendation/` |
| Fashion intelligence | `ai/fashion_intelligence/`, `ai/intelligence/` |
| Reasoning agent | `ai/fashion_reasoning/agent.py` |
| Ollama | `ai/gateway/ollama_gateway.py` |
| Caches | `ai/cache/`, `ai/wardrobe_index/` |
| Persona / safety | `ai/persona/`, `ai/security/` |

## Wiring
`dependencies.py` builds `AdelleService` with gateway, RAG, engines, conversation repo, etc.  
`SendMessageCommand` handler calls `AdelleService.send_message`.

---

# Chapter 21 — Ollama

## Technology pause: Ollama
| | |
|--|--|
| Problem | Run LLMs locally without cloud API keys |
| How | HTTP server; Assorté uses `POST {base}/api/chat` via `OllamaGateway.complete` |
| Why | Privacy; course/local demo; `settings.ollama_base_url` |
| Alternatives | OpenAI API — needs keys; not default here |
| Compose | `docker-compose.yml` service `assorti-ollama:11434` |

## `OllamaGateway` constructor
`base_url`, `model` (default settings `llama3.2`), `timeout_seconds` (120), `num_ctx` (8192), optional shared `httpx.Client`.

## `complete` behavior
Builds messages, `stream: false`, temperature, optional `format: json`, `num_predict` from max tokens.  
Maps timeouts → `LLMTimeoutError`; HTTP errors → `LLMConnectionError`.  
Logs timing metrics from Ollama response.

Embeddings: separate `OllamaEmbeddingService` using `settings.ollama_embedding_model` (`nomic-embed-text`).

---

# Chapter 22 — Adèle AI Stylist

## Class `AdelleService`

### Constructor dependencies (must be able to list categories)
Conversation repo, intent detector, wardrobe context builder, knowledge retriever, prompt builder, response validator/enricher, LLM gateway, prompt registry, config, fashion intelligence engine, optional outfit candidate engine, outfit fashion intelligence, fashion reasoning agent, wardrobe provider, readiness evaluators, few-shot selector, outfit service.

### `AdelleServiceConfig` (from settings)
Temperature, max conversation messages, max output tokens, RAG top-k values, etc. (see settings fields `adelle_*`, `rag_*`).

### `send_message` runtime (high level, as coded)
```text
send_message(user, conversation_id, payload)
  load conversation by id+user → 404 domain error if missing
  apply_session_retry_to_payload(session_state)
  try: _send_message_orchestration(...)
  except ConversationNotFoundError: re-raise
  except Exception: _handle_graceful_failure(...)  # never crash chat UI hard
```

### Orchestration responsibilities (methods exist — name them in defense)
Intent handling branches such as:
- prompt injection / safety (`_handle_prompt_injection`)
- conversational closure / personal questions
- wardrobe analysis / shopping / color advice / item compatibility
- outfit clarification, incomplete wardrobe, bridal gap, style adjustment
- `_select_outfit_with_reasoning`, `_generate_outfit_candidate`
- grounding retries `_complete_with_grounding_retries`
- persist messages / outfit consultation / enrich structured payload

**Defense honesty:** Adèle is a **large orchestration service**, not a single LLM call. Deterministic engines + validators + LLM narrative.

## Desktop side
`StylistPresenter` uses `QThread` workers; `ApiClient` AI timeout 120s; conversation list/detail/message endpoints.

---

# Chapter 23 — RAG

## Technology pause: RAG
| | |
|--|--|
| Problem | Ground answers in fashion knowledge / docs without stuffing entire corpus into every prompt |
| How | Embed → store vectors → retrieve top-k → inject into prompt |
| Why | Better styling knowledge than raw LLM memory |
| Settings | `rag_top_k`, `rag_top_k_outfit`, `rag_vector_store_path` (default `./database/rag_vectors.json`) |

## Modules
- `embedding_service.py` — Ollama embeddings  
- `vector_store.py` — `LocalVectorStore` (JSON file store)  
- `retriever.py` — `KnowledgeRetriever`  
- `document_ingester.py` — ingest knowledge  

**Not Azure Cognitive Search** in default implementation — local JSON vector store.

---

# Chapter 24 — Conversation Management

## Backend
- Models: `AIConversation`, `AIMessage`  
- `ConversationService` — list/get/create/rename/delete; builds response schemas  
- `ConversationRepository` — persistence; **list query uses correlated scalar subquery** for message counts (Azure-safe)  
- Router → CQRS `ListConversationsQuery`, `GetConversationQuery`, commands for CRUD + `SendMessageCommand`

## Session state
`AIConversation.session_state` JSON — outfit consultation progress / retries (`apply_session_retry_to_payload`).

## Desktop
History sidebar + chat; presenter loads conversations then messages.

### Flow — list conversations
```text
Stylist UI → GET /conversations?page&page_size
 → ListConversationsQuery → ConversationService.list_conversations
 → ConversationRepository.list_by_user + count_by_user
```

### Flow — send message
```text
POST /conversations/{id}/messages
 → SendMessageCommand → AdelleService.send_message
 → persist user+assistant messages (via repo/service paths inside orchestration)
 → SendMessageResponse with structured_payload
```

---

# Chapter 25 — Outfit Recommendation Pipeline

## Implemented ideas (module names to cite)
- Rule-based candidate engine: `ai/recommendation/rule_based_engine.py`  
- Scoring / completeness / refinement / occasion context under `recommendation/`  
- `OutfitFashionIntelligenceEngine` evaluators (color, texture, versatility, …)  
- `AdeleFashionReasoningAgent` for explanations  
- Validators: `outfit_recommendation_validator.py`, readiness evaluators  
- Optional save via outfit service from chat (“Saved” in UI)

## Defense narrative
“Candidates are produced deterministically from the user’s wardrobe, scored by fashion rules, then Adèle explains and structures the response; LLM is not free to invent garments not in context (grounding retries).”

---

# Chapter 26 — Caching

## Implemented
- `WardrobeContextCache`, `WardrobeVersionService` (`ai/cache/`)  
- `WardrobeIndexCache` + `CachedOutfitWardrobeProvider` (`ai/wardrobe_index/`)  

**Why:** Outfit/AI paths repeatedly need wardrobe snapshots; versioning invalidates when clothing/outfits change.

**What breaks without cache:** Higher latency; more DB load — correctness should still hold if providers fall back to DB (implementation detail in provider).

---

# Chapter 27 — Validation

## Layers
1. **Pydantic** request/response schemas (`backend/app/schemas/`, `ai/schemas/`).  
2. **Service-level** domain checks (e.g. email already registered).  
3. **AI response_validator / enricher** — structure Adèle JSON before client render.  
4. **Desktop** presenters — empty field checks (login email/password).  
5. **Image upload** — extension, content-type, size (`clothing_item_image_storage.validate_image_upload`).

---

# Chapter 28 — Error Handling

## Backend
- Domain `AppError` hierarchy in `core/exceptions.py`  
- Handlers registered in `main.py` → consistent JSON errors  
- AI: `_handle_graceful_failure` returns a controlled chat response instead of 500 for many failures  
- Event store auth `append` may log and return `None` (soft failure)

## Desktop
- `ApiClientError` messages surfaced via `show_error`  
- `SessionExpiredError` → lifecycle → login  
- Stylist graceful error helpers under `desktop/modules/stylist/graceful_errors.py`

---

# Chapter 29 — Upload System

*(Numbering aligned with user list item 29)*

## Implementation
`backend/app/utils/clothing_item_image_storage.py`:
- Root: `PROJECT_ROOT/uploads`  
- Subdirs: `clothing-items/{user_id}/`, `user-avatars/{user_id}/`  
- Max 5MB; jpg/jpeg/png/webp  
- DB stores **public path** like `/uploads/clothing-items/...`  
- FastAPI `StaticFiles` mounts `/uploads`

## Flow — clothing image
```text
Desktop multipart upload
 → API UploadClothingImageCommand
 → ClothingItemService / handler
 → validate + save_clothing_item_image
 → update clothing_items.image_path
 → client loads via API host + path
```

---

## Part C checklist
- [ ] Draw Adèle send_message happy path  
- [ ] Name Ollama endpoints and models from settings  
- [ ] Explain local RAG JSON store  
- [ ] Explain conversation list Azure fix  
- [ ] Explain uploads vs DB  
