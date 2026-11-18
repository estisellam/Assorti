"""Registry facade for professional fashion knowledge retrieval."""

from __future__ import annotations

from functools import lru_cache

from app.ai.fashion_knowledge.loader import ProfessionalKnowledgeLoader, get_professional_knowledge_loader
from app.ai.fashion_knowledge.retriever import FashionKnowledgeRetriever, get_fashion_knowledge_retriever
from app.ai.fashion_knowledge.schemas import (
    FashionKnowledgeBundle,
    KnowledgeEvaluationContext,
    ProfessionalKnowledgeModule,
)


class FashionKnowledgeRegistry:
    """Facade over the data-driven knowledge loader and targeted retriever."""

    def __init__(
        self,
        *,
        loader: ProfessionalKnowledgeLoader | None = None,
        retriever: FashionKnowledgeRetriever | None = None,
    ) -> None:
        self._loader = loader or get_professional_knowledge_loader()
        self._retriever = retriever or FashionKnowledgeRetriever(loader=self._loader)

    def list_module_ids(self) -> tuple[str, ...]:
        """Return all loaded professional knowledge module identifiers."""
        return self._loader.list_module_ids()

    def get_module(self, module_id: str) -> ProfessionalKnowledgeModule | None:
        """Return one loaded knowledge module by identifier."""
        return self._loader.get(module_id)

    def register_module(self, module: ProfessionalKnowledgeModule) -> None:
        """Register an additional knowledge module at runtime."""
        self._loader.register_module(module)

    def build_bundle(self, context: KnowledgeEvaluationContext) -> FashionKnowledgeBundle:
        """Retrieve only the knowledge relevant to the current styling request."""
        return self._retriever.retrieve(context)


@lru_cache(maxsize=1)
def get_fashion_knowledge_registry() -> FashionKnowledgeRegistry:
    """Return the cached default fashion knowledge registry."""
    return FashionKnowledgeRegistry()
