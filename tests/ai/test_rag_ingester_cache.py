"""Tests for shared RAG ingester behavior."""

from __future__ import annotations


from app.ai.rag.document_ingester import KnowledgeDocumentIngester
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary


def test_ingester_instance_retains_user_index_version(primary_user) -> None:
    """User index version survives on the ingester instance across calls."""
    ingester = KnowledgeDocumentIngester.__new__(KnowledgeDocumentIngester)
    ingester._user_index_versions = {}
    ingester._global_index_built = True
    ingester._embed_documents = lambda documents: documents  # type: ignore[method-assign]
    ingester._vector_store = type("Store", (), {"upsert": lambda self, docs: None})()
    ingester._build_user_documents = lambda user_id, wardrobe_context: [object()]  # type: ignore[method-assign, return-value]

    user_id = primary_user.id
    context = WardrobeContext(
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=1, total_outfits=0, favorite_items_count=0),
    )
    fingerprint = KnowledgeDocumentIngester.wardrobe_fingerprint(context)

    embed_calls = {"count": 0}

    def _embed(documents: list[object]) -> list[object]:
        embed_calls["count"] += 1
        return documents

    ingester._embed_documents = _embed  # type: ignore[method-assign]

    ingester.index_user_context(
        user_id=user_id,
        wardrobe_context=context,
        wardrobe_version=fingerprint,
    )
    ingester.index_user_context(
        user_id=user_id,
        wardrobe_context=context,
        wardrobe_version=fingerprint,
    )

    assert embed_calls["count"] == 1
