"""Unit tests for rich Adèle response enrichment and gap analysis."""

import json
from uuid import UUID

import pytest

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.prompt_output import AdellePromptOutput
from app.ai.schemas.recommendation_constants import RecommendationPriority
from app.ai.schemas.structured_response import (
    ConfidenceBreakdown,
    ItemRecommendationDetail,
    ShoppingRecommendation,
)
from app.ai.schemas.wardrobe_context import (
    CategoryCount,
    ColorCount,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeSummary,
)
from app.ai.services.response_enricher import ResponseEnricher
from app.ai.services.response_validator import ResponseValidator, ValidationContext
from app.ai.services.wardrobe_gap_analyzer import WardrobeGapAnalyzer

KNOWN_ITEM_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def _validation_context() -> ValidationContext:
    return ValidationContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        allowed_item_ids=frozenset({KNOWN_ITEM_ID}),
        allowed_outfit_ids=frozenset(),
    )


def test_backward_compatible_legacy_payload_still_validates() -> None:
    """Legacy responses with only recommended_item_ids remain valid."""
    payload = {
        "assistant_message": "Try your navy tee.",
        "recommended_item_ids": [str(KNOWN_ITEM_ID)],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [
            {
                "item_id": str(KNOWN_ITEM_ID),
                "outfit_id": None,
                "explanation": "Navy works for casual summer outfits.",
            }
        ],
        "confidence": 0.85,
    }
    validator = ResponseValidator()
    result = validator.validate_and_repair(json.dumps(payload), _validation_context())

    assert result.output.recommended_item_ids == [KNOWN_ITEM_ID]
    assert len(result.output.item_recommendations) == 1


def test_rich_item_recommendation_scoring_is_validated() -> None:
    """Rich item recommendations validate scores and match factors."""
    payload = {
        "assistant_message": "Wear your navy tee.",
        "recommended_item_ids": [str(KNOWN_ITEM_ID)],
        "item_recommendations": [
            {
                "item_id": str(KNOWN_ITEM_ID),
                "recommendation_score": 1.4,
                "confidence": 0.91,
                "recommendation_priority": "high",
                "match_factors": ["requested_style", "invalid_factor", "season_match"],
                "explanation": "Strong summer casual option.",
                "generated_from": ["requested_style", "color_harmony", "unknown_source"],
            }
        ],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 0.91,
    }
    validator = ResponseValidator()
    result = validator.validate_and_repair(json.dumps(payload), _validation_context())
    recommendation = result.output.item_recommendations[0]

    assert result.repaired is True
    assert recommendation.recommendation_score == 1.0
    assert recommendation.match_factors == ["requested_style", "season_match"]
    assert "unknown_source" not in recommendation.generated_from
    assert recommendation.recommendation_priority == RecommendationPriority.HIGH


def test_enricher_adds_metadata_and_confidence_breakdown() -> None:
    """Enrichment adds metadata and confidence breakdown to legacy output."""
    output = AdellePromptOutput(
        assistant_message="Try your navy tee.",
        recommended_item_ids=[KNOWN_ITEM_ID],
        confidence=0.88,
        explanations=[
            {
                "item_id": str(KNOWN_ITEM_ID),
                "explanation": "Navy is versatile.",
            }
        ],
    )
    context = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(requested_style="minimal"),
        wardrobe_summary=WardrobeSummary(total_items=3),
    )
    enricher = ResponseEnricher()

    enriched = enricher.enrich(
        output,
        wardrobe_context=context,
        model_name="test-model",
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
    )

    assert enriched.recommendation_metadata is not None
    assert enriched.recommendation_metadata.model_name == "test-model"
    assert enriched.confidence_breakdown is not None
    assert enriched.confidence_breakdown.overall_confidence == 0.88
    assert len(enriched.item_recommendations) == 1
    assert enriched.explainability is not None


def test_wardrobe_gap_analyzer_detects_structured_gaps() -> None:
    """Gap analysis returns structured wardrobe insights."""
    context = WardrobeContext(
        intent=AdelleIntent.WARDROBE_ANALYSIS,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=2),
        category_breakdown=[CategoryCount(category="Tops", count=2)],
        color_distribution=[ColorCount(color="black", count=2)],
        underrepresented_categories=["Bottoms"],
    )
    analyzer = WardrobeGapAnalyzer()

    gaps = analyzer.analyze(context)

    assert "Bottoms" in gaps.missing_categories
    assert gaps.missing_casual_wear is True
    assert gaps.missing_formal_wear is True
    assert len(gaps.gaps) >= 1


def test_structured_shopping_recommendations_are_preserved() -> None:
    """Structured shopping fields survive validation and enrichment."""
    payload = {
        "assistant_message": "Add beige chinos.",
        "recommended_item_ids": [],
        "recommended_outfit_ids": [],
        "missing_categories": ["Bottoms"],
        "shopping_recommendations": [
            {
                "suggestion": "Beige chinos",
                "reasoning": "They balance your navy tops.",
                "category": "bottoms",
                "priority": "high",
                "related_styles": ["minimal"],
                "estimated_impact": "high",
                "generated_from": ["wardrobe_statistics", "invalid_source"],
            }
        ],
        "explanations": [
            {
                "item_id": None,
                "outfit_id": None,
                "explanation": "Shopping suggestions address wardrobe gaps.",
            }
        ],
        "confidence": 0.8,
    }
    validator = ResponseValidator()
    context = ValidationContext(
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        allowed_item_ids=frozenset(),
        allowed_outfit_ids=frozenset(),
    )
    result = validator.validate_and_repair(json.dumps(payload), context)
    enricher = ResponseEnricher()
    enriched = enricher.enrich(
        result.output,
        wardrobe_context=WardrobeContext(
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=1),
            underrepresented_categories=["Bottoms"],
        ),
        model_name="test-model",
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
    )

    shopping = enriched.shopping_recommendations[0]
    assert shopping.category == "bottoms"
    assert shopping.priority == RecommendationPriority.HIGH
    assert shopping.estimated_impact is not None
    assert enriched.wardrobe_gaps is not None
    assert "invalid_source" not in shopping.generated_from


def test_invalid_recommendation_priority_is_repaired() -> None:
    """Unknown recommendation priorities are repaired to medium."""
    payload = {
        "assistant_message": "Recommendation.",
        "recommended_item_ids": [str(KNOWN_ITEM_ID)],
        "item_recommendations": [
            {
                "item_id": str(KNOWN_ITEM_ID),
                "recommendation_score": 0.8,
                "confidence": 0.8,
                "recommendation_priority": "urgent",
                "match_factors": [],
                "explanation": "Valid item.",
                "generated_from": ["llm_reasoning"],
            }
        ],
        "recommended_outfit_ids": [],
        "missing_categories": [],
        "shopping_recommendations": [],
        "explanations": [],
        "confidence": 0.8,
    }
    validator = ResponseValidator()
    result = validator.validate_and_repair(json.dumps(payload), _validation_context())

    assert result.output.item_recommendations[0].recommendation_priority == RecommendationPriority.MEDIUM
