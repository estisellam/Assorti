"""Transactional private RAG storage; no account-owned snapshots in JSON/memory."""
from uuid import UUID

from sqlalchemy import delete, select

from app.ai.cache.durable_erasure import SessionFactory, lock_active, transaction
from app.ai.rag.schemas import IndexedDocument
from app.models.account_lifecycle import PrivateRagDocument


class PrivateRagStore:
    def __init__(self, factory: SessionFactory | None = None) -> None:
        self.factory = factory

    def upsert(self, documents: list[IndexedDocument]) -> None:
        # Stable order prevents lock-order inversion for mixed-owner batches.
        for owner in sorted({d.user_id for d in documents}, key=str):
            with transaction(self.factory) as session:
                if not lock_active(session, owner):
                    continue
                for document in documents:
                    if document.user_id != owner:
                        continue
                    key = (owner, document.id)
                    row = session.get(PrivateRagDocument, key)
                    if row is None:
                        row = PrivateRagDocument(user_id=owner, document_id=document.id)
                        session.add(row)
                    row.payload = document.model_dump(mode="json")

    def documents(self, owner: UUID) -> list[IndexedDocument]:
        with transaction(self.factory) as session:
            if not lock_active(session, owner):
                return []
            return [IndexedDocument.model_validate(p) for p in session.scalars(
                select(PrivateRagDocument.payload).where(PrivateRagDocument.user_id == owner)
            )]

    def get(self, document_id: str) -> IndexedDocument | None:
        # Internal ID lookup, used for embedding reuse. Scope each result through
        # the same authoritative owner lock as searches and writes.
        with transaction(self.factory) as session:
            owners = list(session.scalars(select(PrivateRagDocument.user_id).where(
                PrivateRagDocument.document_id == document_id,
            )))
        if len(owners) != 1:
            return None
        return next((d for d in self.documents(owners[0]) if d.id == document_id), None)

    def count(self) -> int:
        # Never count inaccessible/deleted rows as available documents.
        with transaction(self.factory) as session:
            owners = list(session.scalars(select(PrivateRagDocument.user_id).distinct()))
        return sum(len(self.documents(owner)) for owner in owners)

    def clear(self) -> None:
        with transaction(self.factory) as session:
            session.execute(delete(PrivateRagDocument))
