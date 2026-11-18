# RAG — Retrieval-Augmented Generation

Assorté augments Adèle's LLM prompts with semantically retrieved fashion knowledge. RAG runs on every Adèle message after intent detection and before prompt construction.

---

## Pipeline

```text
Knowledge documents (.md)
    ↓
KnowledgeDocumentIngester (chunk + index)
    ↓
EmbeddingService (Ollama nomic-embed-text)
    ↓
LocalVectorStore (database/rag_vectors.json)
    ↓
KnowledgeRetriever (semantic search, intent-filtered)
    ↓
PromptBuilder (inject into LLM context)
```

---

## Components

| Component | Path | Role |
|-----------|------|------|
| Documents | `backend/app/ai/knowledge/documents/` | 28 markdown knowledge files |
| Ingester | `backend/app/ai/rag/document_ingester.py` | Chunk, index global and user context |
| Embeddings | `backend/app/ai/rag/embedding_service.py` | Ollama embedding API |
| Vector store | `backend/app/ai/rag/vector_store.py` | JSON-backed local store |
| Retriever | `backend/app/ai/rag/retriever.py` | Top-k semantic search |
| Schemas | `backend/app/ai/rag/schemas.py` | Collections, query, result types |

---

## Knowledge Documents

28 markdown files covering fashion domains:

- Color theory, pairings, Japanese aesthetics
- Style guides: classic, minimalist, quiet luxury, old money, parisian chic, boho, streetwear, romantic
- Occasion rules, seasonal rules, dress codes
- Texture mixing, layering, silhouette balance, statement pieces
- Shoes and bags, jewelry and metals
- Editorial and bold styling

---

## Collections and Intent Filtering

`RagCollection` and `INTENT_COLLECTIONS` in `backend/app/ai/rag/schemas.py` map each `AdelleIntent` to allowed document collections. The retriever filters search results to relevant collections per intent.

Example: outfit recommendations retrieve occasion rules and color pairings; wardrobe analysis retrieves balance and gap-related documents.

---

## User Context Indexing

On each retrieval, the ingester indexes a fingerprint of the user's wardrobe context:

- Wardrobe version token from `WardrobeVersionService`
- Per-user context chunks derived from `WardrobeContext`

This enables retrieval that considers the user's actual inventory alongside global knowledge.

---

## Configuration

| Setting | Default | Purpose |
|---------|---------|---------|
| `RAG_TOP_K` | `5` | Default documents retrieved |
| `RAG_TOP_K_OUTFIT` | `2` | Reduced top-k for outfit prompts |
| `RAG_VECTOR_STORE_PATH` | `./database/rag_vectors.json` | Persisted vectors |
| `OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` | Embedding model |

Configured in `backend/app/config/settings.py`.

---

## Caching

The document ingester maintains a global index cache. Wardrobe context re-indexing is keyed by wardrobe version to avoid redundant embedding on unchanged wardrobes.

Tests: `tests/ai/test_rag_ingester_cache.py`, `tests/ai/test_rag_pipeline.py`

---

## Related Documentation

- [`AI_ARCHITECTURE.md`](AI_ARCHITECTURE.md) — full AI pipeline
- [`PROMPTS.md`](PROMPTS.md) — how retrieved knowledge enters prompts
- [`docs/10_AI_Context.md`](docs/10_AI_Context.md) — AI development context
