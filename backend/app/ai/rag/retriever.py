"""Semantic retrieval for Adèle prompt augmentation."""

from __future__ import annotations

import logging
import time
from uuid import UUID

from app.ai.cache.account_erasure import require_snapshot_access
from app.ai.rag.document_ingester import KnowledgeDocumentIngester
from app.ai.rag.embedding_service import EmbeddingService
from app.ai.rag.schemas import (
    INTENT_COLLECTIONS,
    RagCollection,
    RetrievalQuery,
    RetrievalResult,
    style_question_collections,
)
from app.ai.rag.vector_store import LocalVectorStore
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import WardrobeContext

logger = logging.getLogger(__name__)


def _lexical_style_query(query: str) -> str:
    extra: list[str] = []
    if any(token in query for token in ("אדום", "צבע", "red", "color")):
        extra.extend(["red", "color", "harmony", "אדום"])
    if any(token in query.lower() for token in ("קז", "סמארט", "casual", "הבדל")):
        extra.extend(["casual", "smart", "dress code"])
    if any(token in query.lower() for token in ("נעל", "ספורט", "שמלה", "sneaker", "dress")):
        extra.extend(["sneaker", "dress", "shoe", "formality"])
    return f"{query} {' '.join(extra)}"


class KnowledgeRetriever:
    """Retrieve the most relevant knowledge for an Adèle request."""

    def __init__(
        self,
        *,
        embedding_service: EmbeddingService,
        vector_store: LocalVectorStore,
        document_ingester: KnowledgeDocumentIngester,
        default_top_k: int = 5,
    ) -> None:
        self._embedding_service = embedding_service
        self._vector_store = vector_store
        self._document_ingester = document_ingester
        self._default_top_k = default_top_k

    def retrieve(
        self,
        *,
        query: str,
        user_id: UUID,
        intent: AdelleIntent,
        wardrobe_context: WardrobeContext,
        top_k: int | None = None,
    ) -> RetrievalResult:
        """Retrieve top-k documents relevant to the user message."""
        require_snapshot_access(user_id)
        started_at = time.perf_counter()
        normalized_query = query.strip()
        if not normalized_query:
            return RetrievalResult(query=normalized_query, documents=[], latency_ms=0)

        self._document_ingester.ensure_global_index()
        if intent != AdelleIntent.STYLE_QUESTION:
            wardrobe_version = self._document_ingester.wardrobe_fingerprint(wardrobe_context)
            logger.info(
                "rag_retrieve_start user_id=%s intent=%s wardrobe_version=%s",
                user_id,
                intent.value,
                wardrobe_version,
            )
            self._document_ingester.index_user_context(
                user_id=user_id,
                wardrobe_context=wardrobe_context,
                wardrobe_version=wardrobe_version,
            )
        else:
            logger.info(
                "rag_retrieve_start user_id=%s intent=%s mode=lexical",
                user_id,
                intent.value,
            )

        allowed_collections = frozenset(
            INTENT_COLLECTIONS.get(intent, tuple(RagCollection.GLOBAL_COLLECTIONS))
        )
        if intent == AdelleIntent.STYLE_QUESTION:
            allowed_collections = frozenset(style_question_collections(normalized_query))
            documents = self._vector_store.search_lexical(
                query=_lexical_style_query(normalized_query),
                top_k=top_k or self._default_top_k,
                allowed_collections=allowed_collections,
                user_id=user_id,
            )
            latency_ms = int((time.perf_counter() - started_at) * 1000)
            require_snapshot_access(user_id)
            return RetrievalResult(
                query=normalized_query,
                documents=documents,
                latency_ms=latency_ms,
            )
        query_embedding = self._embedding_service.embed(normalized_query)
        documents = self._vector_store.search(
            query_embedding=query_embedding,
            top_k=top_k or self._default_top_k,
            allowed_collections=allowed_collections,
            user_id=user_id,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        require_snapshot_access(user_id)
        return RetrievalResult(
            query=normalized_query,
            documents=documents,
            latency_ms=latency_ms,
        )
