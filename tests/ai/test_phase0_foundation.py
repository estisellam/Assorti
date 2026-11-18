"""Phase 0 foundation tests for Adèle backend."""

from __future__ import annotations

import json

from app.ai.cache.wardrobe_context_cache import WardrobeContextCache, WardrobeContextCacheKey
from app.ai.persona.adele_laurent import ADELE_LAURENT_PERSONA, MAX_FRENCH_EXPRESSIONS_PER_RESPONSE
from app.ai.prompts.system import ADELE_SYSTEM_PERSONA
from app.ai.persona.system import STYLE_ARCHETYPE_GROUNDING
from app.ai.rag.document_ingester import KnowledgeDocumentIngester
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary
from app.ai.services.response_validator import ResponseValidator, ValidationContext


def test_persona_is_wired_into_system_prompt() -> None:
    """Adèle Laurent persona is the active system prompt source."""
    assert ADELE_LAURENT_PERSONA in ADELE_SYSTEM_PERSONA
    assert "Adèle" in ADELE_SYSTEM_PERSONA
    assert MAX_FRENCH_EXPRESSIONS_PER_RESPONSE == 1
    assert "50 words" in ADELE_SYSTEM_PERSONA
    assert "Bien sûr" in ADELE_SYSTEM_PERSONA
    assert "Paris" in ADELE_SYSTEM_PERSONA


def test_wardrobe_context_cache_returns_deep_copy(primary_user) -> None:
    """Cached wardrobe contexts are isolated from later mutation."""
    cache = WardrobeContextCache()
    user_id = primary_user.id
    key = WardrobeContextCacheKey(
        user_id=user_id,
        intent=AdelleIntent.WARDROBE_ANALYSIS,
        wardrobe_version="abc123",
        requested_style=None,
        requested_occasion=None,
        requested_season=None,
    )
    context = WardrobeContext(
        intent=AdelleIntent.WARDROBE_ANALYSIS,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=3, total_outfits=1, favorite_items_count=0),
    )
    cache.set(key, context)
    cached = cache.get(key)
    assert cached is not None
    cached.wardrobe_summary.total_items = 99
    again = cache.get(key)
    assert again is not None
    assert again.wardrobe_summary.total_items == 3


def test_document_ingester_skips_reindex_for_same_fingerprint(primary_user) -> None:
    """User wardrobe embeddings are not rebuilt when the fingerprint is unchanged."""
    ingester = KnowledgeDocumentIngester.__new__(KnowledgeDocumentIngester)
    ingester._user_index_versions = {}
    ingester._embed_documents = lambda documents: documents  # type: ignore[method-assign]
    ingester._vector_store = type("Store", (), {"upsert": lambda self, docs: None})()
    ingester._build_user_documents = lambda user_id, wardrobe_context: []  # type: ignore[method-assign]

    user_id = primary_user.id
    context = WardrobeContext(
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=2, total_outfits=0, favorite_items_count=0),
    )
    fingerprint = KnowledgeDocumentIngester.wardrobe_fingerprint(context)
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
    assert ingester._user_index_versions[user_id] == fingerprint


def test_response_validator_coerces_string_wardrobe_gaps() -> None:
    """String wardrobe gap lists are repaired before schema validation."""
    payload = {
        "assistant_message": "Your wardrobe is light on seasonal depth.",
        "wardrobe_gaps": {
            "missing_categories": ["outerwear"],
            "color_imbalances": ["navy"],
            "missing_seasonal_items": ["winter", "summer"],
            "gaps": [],
        },
        "explanations": [
            {
                "item_id": None,
                "outfit_id": None,
                "explanation": "Seasonal coverage is limited.",
            }
        ],
        "confidence": 0.76,
    }
    validator = ResponseValidator()
    result = validator.validate_and_repair(
        json.dumps(payload),
        ValidationContext(
            intent=AdelleIntent.WARDROBE_ANALYSIS,
            allowed_item_ids=frozenset(),
            allowed_outfit_ids=frozenset(),
        ),
    )
    assert result.output.wardrobe_gaps is not None
    assert result.output.wardrobe_gaps.color_imbalances[0].color == "navy"
    assert result.output.wardrobe_gaps.missing_seasonal_items[0].season == "winter"


def test_response_validator_filters_owned_shopping_suggestions() -> None:
    """Shopping advice removes suggestions that duplicate owned wardrobe items."""
    payload = {
        "assistant_message": "A beige trench would elevate your outerwear options.",
        "shopping_recommendations": [
            {
                "suggestion": "Beige trench coat",
                "reasoning": "Adds missing outerwear depth.",
            },
            {
                "suggestion": "White linen shirt",
                "reasoning": "Balances your summer tops.",
            },
        ],
        "explanations": [
            {
                "item_id": None,
                "outfit_id": None,
                "explanation": "Shopping suggestions are based on wardrobe gaps.",
            }
        ],
        "confidence": 0.82,
    }
    validator = ResponseValidator()
    result = validator.validate_and_repair(
        json.dumps(payload),
        ValidationContext(
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
            allowed_item_ids=frozenset(),
            allowed_outfit_ids=frozenset(),
            owned_shopping_signatures=frozenset({"beige trench coat"}),
        ),
    )
    suggestions = [entry.suggestion for entry in result.output.shopping_recommendations]
    assert suggestions == ["White linen shirt"]
    assert result.repaired is True
