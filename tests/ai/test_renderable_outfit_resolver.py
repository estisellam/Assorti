"""Tests for RenderableOutfitResolver."""

from uuid import UUID

from app.ai.recommendation.renderable_outfit_resolver import RenderableOutfitResolver
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.services.outfit_recommendation_validator import (
    OutfitRecommendationFailureReason,
    validate_outfit_recommendation,
)
from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex


def _item(uid: str, category: str, name: str, color: str = "navy") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(uid),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


def _index_with_shoe_only_in_index() -> WardrobeIndex:
    return WardrobeIndex(
        user_id=UUID("99999999-9999-4999-8999-999999999999"),
        version_token="test",
        garments=(
            IndexedGarment(
                item=_item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                bucket="top",
            ),
            IndexedGarment(
                item=_item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
                bucket="bottom",
            ),
            IndexedGarment(
                item=_item("11111111-1111-4111-8111-111111111104", "Shoes", "Nude Loafers", "nude"),
                bucket="shoe",
            ),
        ),
        total_items=3,
    )


class TestRenderableOutfitResolver:
    """Resolve selected outfit IDs from WardrobeIndex as the authoritative source."""

    def test_resolves_all_items_from_wardrobe_index(self) -> None:
        wardrobe_index = _index_with_shoe_only_in_index()
        item_ids = (
            UUID("11111111-1111-4111-8111-111111111101"),
            UUID("11111111-1111-4111-8111-111111111102"),
            UUID("11111111-1111-4111-8111-111111111104"),
        )
        resolution = RenderableOutfitResolver().resolve(
            item_ids,
            wardrobe_index=wardrobe_index,
        )
        assert resolution.is_complete is True
        assert len(resolution.items) == 3
        assert [item["name"] for item in resolution.items] == [
            "White Blouse",
            "Black Pants",
            "Nude Loafers",
        ]

    def test_index_only_shoe_passes_validation_when_resolved_from_index(self) -> None:
        from app.ai.recommendation.engine import OutfitCandidate

        wardrobe_index = _index_with_shoe_only_in_index()
        item_ids = (
            UUID("11111111-1111-4111-8111-111111111101"),
            UUID("11111111-1111-4111-8111-111111111102"),
            UUID("11111111-1111-4111-8111-111111111104"),
        )
        locked_outfit_items = tuple(
            RenderableOutfitResolver().resolve_items(item_ids, wardrobe_index=wardrobe_index)
        )
        validation = validate_outfit_recommendation(
            outfit_candidate=OutfitCandidate(item_ids=item_ids, score=0.9, rationale_tags=()),
            locked_item_ids=item_ids,
            locked_outfit_items=locked_outfit_items,
        )
        assert validation.is_valid is True

    def test_context_fallback_resolves_items_absent_from_index(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=1),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
            ],
        )
        item_ids = (UUID("11111111-1111-4111-8111-111111111101"),)
        resolution = RenderableOutfitResolver().resolve(
            item_ids,
            wardrobe_index=None,
            fallback_context=wardrobe,
        )
        assert resolution.is_complete is True
        assert resolution.items[0]["name"] == "White Blouse"

    def test_context_fallback_cannot_resolve_index_only_items(self) -> None:
        from app.ai.recommendation.engine import OutfitCandidate

        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=2),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
            ],
        )
        item_ids = (
            UUID("11111111-1111-4111-8111-111111111101"),
            UUID("11111111-1111-4111-8111-111111111102"),
            UUID("11111111-1111-4111-8111-111111111104"),
        )
        locked_outfit_items = tuple(
            RenderableOutfitResolver().resolve_items(
                item_ids,
                wardrobe_index=None,
                fallback_context=wardrobe,
            )
        )
        validation = validate_outfit_recommendation(
            outfit_candidate=OutfitCandidate(item_ids=item_ids, score=0.9, rationale_tags=()),
            locked_item_ids=item_ids,
            locked_outfit_items=locked_outfit_items,
        )
        assert validation.is_valid is False
        assert validation.reason == OutfitRecommendationFailureReason.INCOMPLETE_LOCKED_ITEMS

    def test_wardrobe_index_takes_precedence_over_context(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=1),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111104", "Shoes", "Wrong Name", "red"),
            ],
        )
        wardrobe_index = _index_with_shoe_only_in_index()
        item_ids = (UUID("11111111-1111-4111-8111-111111111104"),)
        resolution = RenderableOutfitResolver().resolve(
            item_ids,
            wardrobe_index=wardrobe_index,
            fallback_context=wardrobe,
        )
        assert resolution.items[0]["name"] == "Nude Loafers"
