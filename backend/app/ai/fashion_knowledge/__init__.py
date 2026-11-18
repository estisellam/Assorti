"""Modular fashion knowledge system for Adèle reasoning."""

from app.ai.fashion_knowledge.loader import ProfessionalKnowledgeLoader, get_professional_knowledge_loader
from app.ai.fashion_knowledge.registry import FashionKnowledgeRegistry, get_fashion_knowledge_registry
from app.ai.fashion_knowledge.retriever import FashionKnowledgeRetriever, get_fashion_knowledge_retriever
from app.ai.fashion_knowledge.style_ontology import (
    StyleOntologyRegistry,
    evaluate_archetype_alignment,
    get_style_archetype,
    get_style_ontology_registry,
)
from app.ai.fashion_knowledge.trend_service import TrendRetrievalService, get_trend_retrieval_service

__all__ = (
    "FashionKnowledgeRegistry",
    "FashionKnowledgeRetriever",
    "ProfessionalKnowledgeLoader",
    "StyleOntologyRegistry",
    "TrendRetrievalService",
    "evaluate_archetype_alignment",
    "get_fashion_knowledge_registry",
    "get_fashion_knowledge_retriever",
    "get_professional_knowledge_loader",
    "get_style_archetype",
    "get_style_ontology_registry",
    "get_trend_retrieval_service",
)
