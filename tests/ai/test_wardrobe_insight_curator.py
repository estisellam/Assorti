"""Tests for curated wardrobe insights and shopping advice."""

from uuid import UUID

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.recommendation_constants import RecommendationPriority, WardrobeGapType
from app.ai.schemas.structured_response import ShoppingRecommendation, WardrobeGapAnalysis, WardrobeGapEntry
from app.ai.schemas.wardrobe_context import (
    ColorCount,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.services.wardrobe_insight_curator import WardrobeInsightCurator


def _item(item_id: str, name: str, *, category: str, color: str = "navy") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(item_id),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


def test_seasonal_gaps_merge_into_one_card() -> None:
    curator = WardrobeInsightCurator()
    analysis = WardrobeGapAnalysis(
        gaps=[
            WardrobeGapEntry(
                gap_type=WardrobeGapType.MISSING_SEASONAL,
                season="autumn",
                description="Missing autumn",
            ),
            WardrobeGapEntry(
                gap_type=WardrobeGapType.MISSING_SEASONAL,
                season="winter",
                description="Missing winter",
            ),
        ]
    )
    context = WardrobeContext(
        intent=AdelleIntent.WARDROBE_ANALYSIS,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=3),
    )

    curated = curator.curate_gaps(analysis, context=context)

    assert len(curated.analysis.gaps) == 1
    assert curated.analysis.gaps[0].title is not None


def test_insights_are_ranked_and_limited_to_five() -> None:
    curator = WardrobeInsightCurator()
    analysis = WardrobeGapAnalysis(
        gaps=[
            WardrobeGapEntry(
                gap_type=WardrobeGapType.DUPLICATE_CATEGORY,
                category="Tops",
                description="Too many tops",
                severity=RecommendationPriority.LOW,
            ),
            WardrobeGapEntry(
                gap_type=WardrobeGapType.MISSING_CATEGORY,
                category="Bottoms",
                description="Need bottoms",
                severity=RecommendationPriority.HIGH,
            ),
            WardrobeGapEntry(
                gap_type=WardrobeGapType.COLOR_IMBALANCE,
                color="black",
                description="Too much black",
                severity=RecommendationPriority.MEDIUM,
            ),
            WardrobeGapEntry(
                gap_type=WardrobeGapType.MISSING_FORMAL_WEAR,
                description="Need formal wear",
                severity=RecommendationPriority.HIGH,
            ),
            WardrobeGapEntry(
                gap_type=WardrobeGapType.WARDROBE_BALANCE,
                description="Wardrobe feels top-heavy",
                severity=RecommendationPriority.MEDIUM,
            ),
            WardrobeGapEntry(
                gap_type=WardrobeGapType.MISSING_CATEGORY,
                category="Outerwear",
                description="Need outerwear",
                severity=RecommendationPriority.LOW,
            ),
        ]
    )
    context = WardrobeContext(
        intent=AdelleIntent.WARDROBE_ANALYSIS,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=8),
        color_distribution=[ColorCount(color="black", count=5), ColorCount(color="white", count=2)],
    )

    curated = curator.curate_gaps(analysis, context=context)

    assert curated.displayed_count == 5
    assert curated.total_count == 6
    assert curated.overflow_count == 0
    assert curated.analysis.insight_overflow_count == 0
    assert curated.analysis.gaps[0].gap_type in {
        WardrobeGapType.MISSING_CATEGORY,
        WardrobeGapType.MISSING_FORMAL_WEAR,
    }


def test_shopping_recommendations_skip_already_owned_items() -> None:
    curator = WardrobeInsightCurator()
    context = WardrobeContext(
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=2),
        wardrobe_items=[
            _item("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1", "Beige Chinos", category="Trousers", color="beige"),
            _item("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2", "Navy Tee", category="Tops", color="navy"),
        ],
    )
    recommendations = [
        ShoppingRecommendation(
            suggestion="Beige chinos",
            reasoning="They would balance your wardrobe.",
            category="bottoms",
            priority=RecommendationPriority.HIGH,
        ),
        ShoppingRecommendation(
            suggestion="White sneakers",
            reasoning="Useful with your navy tops.",
            category="shoes",
            priority=RecommendationPriority.MEDIUM,
        ),
    ]

    curated = curator.curate_shopping(recommendations, context=context)

    assert len(curated) == 1
    assert curated[0].suggestion == "White sneakers"


def test_personalized_gap_copy_references_existing_tops() -> None:
    curator = WardrobeInsightCurator()
    analysis = WardrobeGapAnalysis(
        gaps=[
            WardrobeGapEntry(
                gap_type=WardrobeGapType.MISSING_CATEGORY,
                category="Bottoms",
                description="Need bottoms",
                severity=RecommendationPriority.HIGH,
            )
        ]
    )
    context = WardrobeContext(
        intent=AdelleIntent.WARDROBE_ANALYSIS,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=3),
        wardrobe_items=[
            _item("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1", "Silk Blouse", category="Blouse", color="ivory"),
            _item("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb2", "Cashmere Knit", category="Knitwear", color="cream"),
        ],
    )

    curated = curator.curate_gaps(analysis, context=context)
    gap = curated.analysis.gaps[0]

    assert gap.title is not None
    assert "Silk Blouse" in gap.description or "Cashmere Knit" in gap.description
    assert gap.action_label is not None
