"""Lightweight local vector index with semantic search."""

from __future__ import annotations

import json
import math
from pathlib import Path
from uuid import UUID

from app.ai.cache.account_erasure import register_cache, snapshot_owner_allowed, synchronized_snapshots
from app.ai.rag.schemas import IndexedDocument, RagCollection, RetrievedDocument


class LocalVectorStore:
    """Shared knowledge in JSON; private documents only in transactional storage."""

    def __init__(self, *, storage_path: Path | None = None, session_factory=None) -> None:
        from app.ai.rag.private_store import PrivateRagStore
        self._private = PrivateRagStore(session_factory)
        self._storage_path = storage_path
        # Never overwrite a legacy mixed/private snapshot, including its old contents.
        self._legacy_private = False
        self._documents: dict[str, IndexedDocument] = {}
        register_cache(self)
        if storage_path is not None and storage_path.exists():
            self._load(storage_path)

    @property
    def document_count(self) -> int:
        """Return the number of indexed documents."""
        return len(self._documents) + self._private.count()

    @synchronized_snapshots
    def upsert(self, documents: list[IndexedDocument]) -> None:
        """Insert or replace documents in the index."""
        private = [d for d in documents if d.user_id is not None and d.collection not in RagCollection.GLOBAL_COLLECTIONS]
        self._private.upsert(private)
        for document in documents:
            if document.user_id is None and document.collection in RagCollection.GLOBAL_COLLECTIONS:
                self._documents[document.id] = document
        self._persist()

    @synchronized_snapshots
    def get_document(self, document_id: str) -> IndexedDocument | None:
        """Return a document by ID when present."""
        document = self._documents.get(document_id)
        if (document is not None and document.user_id is None
                and document.collection in RagCollection.GLOBAL_COLLECTIONS):
            return document
        return self._private.get(document_id)

    @synchronized_snapshots
    def clear(self) -> None:
        """Remove all indexed documents."""
        self._private.clear()
        self._documents.clear()
        self._persist()

    @synchronized_snapshots
    def search(
        self,
        *,
        query_embedding: tuple[float, ...],
        top_k: int,
        allowed_collections: frozenset[str],
        user_id: UUID,
    ) -> list[RetrievedDocument]:
        """Return the most similar documents visible to the authenticated user."""
        scored: list[RetrievedDocument] = []
        for document in [*self._documents.values(), *self._private.documents(user_id)]:
            if document.collection not in allowed_collections:
                continue
            if not self._is_visible_to_user(document, user_id):
                continue
            score = self._cosine_similarity(query_embedding, document.embedding)
            scored.append(
                RetrievedDocument(
                    id=document.id,
                    collection=document.collection,
                    text=document.text,
                    score=score,
                    metadata=document.metadata,
                )
            )

        scored.sort(key=lambda entry: entry.score, reverse=True)
        return scored[:top_k]

    @synchronized_snapshots
    def search_lexical(
        self,
        *,
        query: str,
        top_k: int,
        allowed_collections: frozenset[str],
        user_id: UUID,
    ) -> list[RetrievedDocument]:
        """Rank documents by token overlap without calling an embedding model."""
        tokens = {token for token in query.lower().replace("?", " ").split() if len(token) >= 3}
        if not tokens:
            return []
        scored: list[RetrievedDocument] = []
        for document in [*self._documents.values(), *self._private.documents(user_id)]:
            if document.collection not in allowed_collections:
                continue
            if not self._is_visible_to_user(document, user_id):
                continue
            haystack = document.text.lower()
            hits = sum(1 for token in tokens if token in haystack)
            if hits <= 0:
                continue
            score = min(1.0, hits / max(1, len(tokens)))
            scored.append(
                RetrievedDocument(
                    id=document.id,
                    collection=document.collection,
                    text=document.text,
                    score=score,
                    metadata=document.metadata,
                )
            )
        scored.sort(key=lambda entry: entry.score, reverse=True)
        return scored[:top_k]

    @staticmethod
    def _is_visible_to_user(document: IndexedDocument, user_id: UUID) -> bool:
        if not snapshot_owner_allowed(user_id) or not snapshot_owner_allowed(document.user_id):
            return False
        if document.collection in RagCollection.GLOBAL_COLLECTIONS:
            return document.user_id is None
        return document.user_id == user_id

    @staticmethod
    def _cosine_similarity(
        left: tuple[float, ...],
        right: tuple[float, ...],
    ) -> float:
        if not left or not right or len(left) != len(right):
            return 0.0
        dot_product = sum(a * b for a, b in zip(left, right, strict=True))
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))
        if left_norm == 0.0 or right_norm == 0.0:
            return 0.0
        similarity = dot_product / (left_norm * right_norm)
        return max(0.0, min(1.0, similarity))

    def _persist(self) -> None:
        if self._storage_path is None or self._legacy_private:
            return
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [document.model_dump(mode="json") for document in self._documents.values()
                   if document.user_id is None and document.collection in RagCollection.GLOBAL_COLLECTIONS]
        self._storage_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @synchronized_snapshots
    def _load(self, storage_path: Path) -> None:
        raw = json.loads(storage_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("Vector store file must contain a JSON array.")
        for entry in raw:
            document = IndexedDocument.model_validate(entry)
            if document.user_id is not None or document.collection not in RagCollection.GLOBAL_COLLECTIONS:
                self._legacy_private = True
                continue
            self._documents[document.id] = document

    @synchronized_snapshots
    def _discard_user(self, user_id: UUID) -> None:
        """Drop legacy in-memory entries; durable deletion already purged DB rows.

        Never rewrite historical private JSON during account deletion.
        """
        self._documents = {key: value for key, value in self._documents.items()
                           if value.user_id != user_id}
