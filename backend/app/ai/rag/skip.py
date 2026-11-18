"""Fast-path rules for skipping RAG retrieval."""

from __future__ import annotations

from uuid import UUID

from app.ai.schemas.intent import AdelleIntent


def should_skip_rag_retrieval(
    *,
    intent: AdelleIntent,
    locked_item_ids: tuple[UUID, ...] = (),
) -> bool:
    """Skip generic RAG for outfit generation; fashion ranking uses its own knowledge."""
    if intent == AdelleIntent.OUTFIT_RECOMMENDATION:
        return True
    return bool(locked_item_ids)
