"""Tests for data-driven wardrobe audit generation."""

from uuid import UUID

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.recommendation_constants import RecommendationPriority
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.services.wardrobe_audit import WardrobeAuditService


def _item(uid: str, category: str, name: str, *, color: str) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(uid),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


class TestWardrobeAuditService:
    """Audit reports must cite real wardrobe statistics."""

    def test_observations_include_exact_counts(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.WARDROBE_ANALYSIS,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=9),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Tee", color="white"),
                _item("11111111-1111-4111-8111-111111111102", "Tops", "White Shirt", color="white"),
                _item("11111111-1111-4111-8111-111111111103", "Tops", "Ivory Blouse", color="white"),
                _item("11111111-1111-4111-8111-111111111104", "Tops", "Navy Top", color="navy"),
                _item("11111111-1111-4111-8111-111111111105", "Bottoms", "Black Trousers", color="black"),
                _item("11111111-1111-4111-8111-111111111106", "Bottoms", "Black Skirt", color="black"),
                _item("11111111-1111-4111-8111-111111111107", "Bottoms", "Black Jeans", color="black"),
                _item("11111111-1111-4111-8111-111111111108", "Dresses", "Red Gown", color="red"),
                _item("11111111-1111-4111-8111-111111111109", "Shoes", "Nude Heels", color="nude"),
            ],
        )
        report = WardrobeAuditService().build_report(wardrobe)
        assert any("3 white tops" in observation for observation in report.observations)
        assert any("only 1 navy" in observation.lower() for observation in report.observations)
        assert report.shopping_recommendations
        assert report.ranked_insights[0].impact == RecommendationPriority.HIGH

    def test_capsule_summary_lists_essentials(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.WARDROBE_ANALYSIS,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=4),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Tee", color="white"),
                _item("11111111-1111-4111-8111-111111111102", "Bottoms", "Black Trousers", color="black"),
                _item("11111111-1111-4111-8111-111111111103", "Shoes", "Loafers", color="nude"),
                _item("11111111-1111-4111-8111-111111111104", "Outerwear", "Blazer", color="navy"),
            ],
        )
        report = WardrobeAuditService().build_report(wardrobe, capsule_requested=True)
        assert report.capsule_summary
        assert any("Core essentials" in line for line in report.capsule_summary)
