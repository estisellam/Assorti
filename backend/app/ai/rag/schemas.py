"""Schemas for the local Adèle RAG pipeline."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.ai.schemas.intent import AdelleIntent


class RagCollection:
    """Supported knowledge collections."""

    STYLE_PROFILES = "style_profiles"
    COLOR_HARMONY = "color_harmony"
    OUTFIT_RULES = "outfit_rules"
    DRESS_CODES = "dress_codes"
    SEASONAL_RULES = "seasonal_rules"
    WARDROBE_METADATA = "wardrobe_metadata"
    OUTFIT_KNOWLEDGE = "outfit_knowledge"
    FASHION_GUIDES = "fashion_guides"

    GLOBAL_COLLECTIONS: frozenset[str] = frozenset(
        {
            STYLE_PROFILES,
            COLOR_HARMONY,
            OUTFIT_RULES,
            DRESS_CODES,
            SEASONAL_RULES,
            FASHION_GUIDES,
        }
    )


INTENT_COLLECTIONS: dict[AdelleIntent, tuple[str, ...]] = {
    AdelleIntent.OUTFIT_RECOMMENDATION: (
        RagCollection.STYLE_PROFILES,
        RagCollection.COLOR_HARMONY,
        RagCollection.OUTFIT_RULES,
        RagCollection.DRESS_CODES,
        RagCollection.SEASONAL_RULES,
        RagCollection.WARDROBE_METADATA,
        RagCollection.OUTFIT_KNOWLEDGE,
    ),
    AdelleIntent.SHOPPING_RECOMMENDATION: (
        RagCollection.STYLE_PROFILES,
        RagCollection.OUTFIT_RULES,
        RagCollection.WARDROBE_METADATA,
        RagCollection.FASHION_GUIDES,
    ),
    AdelleIntent.WARDROBE_ANALYSIS: (
        RagCollection.STYLE_PROFILES,
        RagCollection.WARDROBE_METADATA,
        RagCollection.OUTFIT_KNOWLEDGE,
        RagCollection.SEASONAL_RULES,
    ),
    AdelleIntent.ITEM_EVALUATION: (
        RagCollection.STYLE_PROFILES,
        RagCollection.COLOR_HARMONY,
        RagCollection.OUTFIT_RULES,
        RagCollection.WARDROBE_METADATA,
    ),
    AdelleIntent.STYLE_QUESTION: (
        RagCollection.STYLE_PROFILES,
        RagCollection.COLOR_HARMONY,
        RagCollection.OUTFIT_RULES,
        RagCollection.DRESS_CODES,
        RagCollection.SEASONAL_RULES,
        RagCollection.FASHION_GUIDES,
    ),
}


def style_question_collections(query: str) -> tuple[str, ...]:
    """Narrow style-Q RAG to the collections the question actually needs."""
    text = (query or "").lower()
    if any(token in text for token in ("אדום", "צבע", "color", "colours", "colors", "red")):
        return (RagCollection.COLOR_HARMONY,)
    if any(token in text for token in ("קז", "סמארט", "casual", "smart casual", "dress code", "הבדל")):
        return (RagCollection.DRESS_CODES, RagCollection.STYLE_PROFILES)
    if any(
        token in text
        for token in ("נעל", "ספורט", "סניקר", "שמלה", "sneaker", "dress", "shoe", "heel")
    ):
        return (RagCollection.OUTFIT_RULES, RagCollection.DRESS_CODES)
    return INTENT_COLLECTIONS[AdelleIntent.STYLE_QUESTION]


class IndexedDocument(BaseModel):
    """Persisted vector-store document."""

    id: str
    collection: str
    text: str
    embedding: tuple[float, ...] = Field(default_factory=tuple)
    user_id: UUID | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrievedDocument(BaseModel):
    """Top-k document returned by semantic retrieval."""

    id: str
    collection: str
    text: str
    score: float = Field(ge=0.0, le=1.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrievalQuery(BaseModel):
    """Inputs for semantic retrieval."""

    query: str
    user_id: UUID
    intent: AdelleIntent
    top_k: int = Field(default=5, ge=1, le=20)


class RetrievalResult(BaseModel):
    """Retrieved knowledge for prompt augmentation."""

    query: str
    documents: list[RetrievedDocument] = Field(default_factory=list)
    latency_ms: int = 0
