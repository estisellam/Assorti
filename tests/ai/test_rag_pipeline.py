"""Unit tests for the local Adèle RAG pipeline."""

from __future__ import annotations

import math
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest

from app.ai.rag.document_ingester import KnowledgeDocumentIngester
from app.ai.rag.embedding_service import OllamaEmbeddingService
from app.ai.rag.retriever import KnowledgeRetriever
from app.ai.rag.schemas import IndexedDocument, RagCollection, RetrievedDocument
from app.ai.rag.vector_store import LocalVectorStore
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.services.prompt_builder import PromptBuilder, PromptBuildInput
from app.ai.prompts.registry import PromptRegistry
from app.ai.style_knowledge.provider import StyleKnowledgeProvider


class _DeterministicEmbeddingService:
    """Deterministic embedding provider for fast unit tests."""

    def embed(self, text: str) -> tuple[float, ...]:
        tokens = text.lower().split()
        return (
            float(len(tokens)),
            float(sum(len(token) for token in tokens)),
            float(text.count("navy")),
            float(text.count("beige")),
            float(text.count("work")),
        )


@pytest.fixture()
def vector_store(tmp_path) -> LocalVectorStore:
    """Provide an isolated vector store."""
    return LocalVectorStore(storage_path=tmp_path / "vectors.json")


@pytest.fixture()
def ingester(vector_store: LocalVectorStore) -> KnowledgeDocumentIngester:
    """Provide a document ingester with deterministic embeddings."""
    return KnowledgeDocumentIngester(
        style_knowledge_provider=StyleKnowledgeProvider(),
        embedding_service=_DeterministicEmbeddingService(),
        vector_store=vector_store,
    )


@pytest.fixture()
def retriever(
    vector_store: LocalVectorStore,
    ingester: KnowledgeDocumentIngester,
) -> KnowledgeRetriever:
    """Provide a retriever backed by deterministic embeddings."""
    return KnowledgeRetriever(
        embedding_service=_DeterministicEmbeddingService(),
        vector_store=vector_store,
        document_ingester=ingester,
        default_top_k=3,
    )


def test_ollama_embedding_service_returns_vector() -> None:
    """Ollama embedding responses are normalized to float tuples."""
    client = Mock(spec=httpx.Client)
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"embedding": [0.1, 0.2, 0.3]}
    client.post.return_value = response
    service = OllamaEmbeddingService(
        base_url="http://127.0.0.1:11434",
        model="nomic-embed-text",
        timeout_seconds=30,
        client=client,
    )

    vector = service.embed("quiet luxury palette")

    assert vector == (0.1, 0.2, 0.3)
    client.post.assert_called_once()


def test_global_documents_are_indexed(ingester: KnowledgeDocumentIngester, vector_store: LocalVectorStore, primary_user) -> None:
    """Shared fashion knowledge is indexed into global collections."""
    ingester.ensure_global_index()

    assert vector_store.document_count > 0
    documents = vector_store.search(
        query_embedding=_DeterministicEmbeddingService().embed("quiet luxury"),
        top_k=5,
        allowed_collections=frozenset({RagCollection.STYLE_PROFILES}),
        user_id=primary_user.id,
    )
    assert documents
    assert all(document.collection == RagCollection.STYLE_PROFILES for document in documents)


def test_retriever_returns_top_k_documents(retriever: KnowledgeRetriever, primary_user) -> None:
    """Retriever limits results to the configured top-k value."""
    user_id = primary_user.id
    wardrobe_context = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(requested_occasion="work"),
        wardrobe_summary=WardrobeSummary(total_items=1),
        wardrobe_items=[
            WardrobeItemContext(
                id=uuid4(),
                name="Navy Blazer",
                category="Blazers",
                color="navy",
                occasion="work",
            )
        ],
    )

    result = retriever.retrieve(
        query="Suggest a polished work outfit with navy and beige",
        user_id=user_id,
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        wardrobe_context=wardrobe_context,
        top_k=2,
    )

    assert len(result.documents) <= 2
    assert result.latency_ms >= 0


def test_empty_query_returns_no_documents(retriever: KnowledgeRetriever, primary_user) -> None:
    """Blank queries skip retrieval entirely."""
    result = retriever.retrieve(
        query="   ",
        user_id=primary_user.id,
        intent=AdelleIntent.STYLE_QUESTION,
        wardrobe_context=WardrobeContext(
            intent=AdelleIntent.STYLE_QUESTION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(),
        ),
    )

    assert result.documents == []


def test_user_isolation_blocks_foreign_wardrobe(vector_store: LocalVectorStore, primary_user, secondary_user) -> None:
    """Private wardrobe documents are never returned for another user."""
    owner_id = primary_user.id
    other_user_id = secondary_user.id
    vector_store.upsert(
        [
            IndexedDocument(
                id="wardrobe-item:private",
                collection=RagCollection.WARDROBE_METADATA,
                user_id=owner_id,
                text="Private navy blazer for owner only",
                embedding=(1.0, 0.0, 1.0, 0.0, 1.0),
            ),
            IndexedDocument(
                id="style-profile:global",
                collection=RagCollection.STYLE_PROFILES,
                text="Global quiet luxury guidance",
                embedding=(1.0, 0.0, 1.0, 0.0, 0.0),
            ),
        ]
    )

    results = vector_store.search(
        query_embedding=(1.0, 0.0, 1.0, 0.0, 1.0),
        top_k=5,
        allowed_collections=frozenset(
            {RagCollection.WARDROBE_METADATA, RagCollection.STYLE_PROFILES}
        ),
        user_id=other_user_id,
    )

    assert vector_store.get_document("wardrobe-item:private") is not None
    assert all(
        document.collection != RagCollection.WARDROBE_METADATA or "Private" not in document.text
        for document in results
    )
    assert any(document.collection == RagCollection.STYLE_PROFILES for document in results)


def test_prompt_builder_injects_retrieved_documents() -> None:
    """PromptBuilder adds retrieved knowledge ahead of wardrobe context."""
    builder = PromptBuilder(PromptRegistry())
    context = WardrobeContext(
        intent=AdelleIntent.STYLE_QUESTION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(),
    )
    request = builder.build_completion_request(
        PromptBuildInput(
            intent=AdelleIntent.STYLE_QUESTION,
            wardrobe_context=context,
            user_message="Does navy work with beige?",
            retrieved_documents=(
                RetrievedDocument(
                    id="doc-1",
                    collection=RagCollection.COLOR_HARMONY,
                    text="Navy and beige create a balanced neutral contrast.",
                    score=0.91,
                ),
            ),
        )
    )

    user_turn = request.messages[-1].content
    assert "## Fashion Knowledge" in user_turn
    assert "Navy and beige create a balanced neutral contrast." in user_turn


def test_vector_store_persists_documents(tmp_path) -> None:
    """Vector store writes and reloads indexed documents from disk."""
    storage_path = tmp_path / "rag.json"
    store = LocalVectorStore(storage_path=storage_path)
    store.upsert(
        [
            IndexedDocument(
                id="doc-1",
                collection=RagCollection.FASHION_GUIDES,
                text="Layer lightweight knits under structured blazers.",
                embedding=(0.5, 0.5, 0.0, 0.0, 0.0),
            )
        ]
    )

    reloaded = LocalVectorStore(storage_path=storage_path)
    assert reloaded.document_count == 1


def test_retrieval_performance_is_bounded(retriever: KnowledgeRetriever, primary_user) -> None:
    """Retrieval stays fast for the local in-memory index."""
    user_id = primary_user.id
    wardrobe_context = WardrobeContext(
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=10),
        wardrobe_items=[
            WardrobeItemContext(
                id=uuid4(),
                name=f"Item {index}",
                category="Tops",
                color="white",
            )
            for index in range(10)
        ],
    )

    result = retriever.retrieve(
        query="What should I buy next for a minimal wardrobe?",
        user_id=user_id,
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        wardrobe_context=wardrobe_context,
        top_k=5,
    )

    assert result.latency_ms < 1000
    assert math.isfinite(result.documents[0].score if result.documents else 0.0)


@pytest.mark.integration
def test_ollama_embedding_integration() -> None:
    """Integration test against a local Ollama embedding model."""
    service = OllamaEmbeddingService(
        base_url="http://127.0.0.1:11434",
        model="nomic-embed-text",
        timeout_seconds=30,
    )
    try:
        vector = service.embed("Suggest a quiet luxury outfit for work.")
    except Exception as exc:
        pytest.skip(f"Local Ollama embeddings unavailable: {exc}")

    assert len(vector) > 10


def test_settings_keep_chat_vision_and_embedding_models_separate() -> None:
    from app.config.settings import Settings

    settings = Settings()
    assert settings.ollama_model == "llama3.2"
    assert settings.ollama_vision_model == "qwen3-vl:2b-instruct"
    assert settings.ollama_embedding_model == "nomic-embed-text"
    assert settings.fashion_reasoning_provider == "deterministic"
