"""Local retrieval-augmented generation pipeline for Adèle."""

from app.ai.rag.document_ingester import KnowledgeDocumentIngester
from app.ai.rag.embedding_service import EmbeddingService, OllamaEmbeddingService
from app.ai.rag.retriever import KnowledgeRetriever
from app.ai.rag.schemas import IndexedDocument, RetrievalQuery, RetrievalResult
from app.ai.rag.vector_store import LocalVectorStore

__all__ = [
    "EmbeddingService",
    "IndexedDocument",
    "KnowledgeDocumentIngester",
    "KnowledgeRetriever",
    "LocalVectorStore",
    "OllamaEmbeddingService",
    "RetrievalQuery",
    "RetrievalResult",
]
