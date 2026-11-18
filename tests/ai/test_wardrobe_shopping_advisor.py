"""Tests for deterministic wardrobe shopping advice."""

from uuid import uuid4

from app.ai.services.wardrobe_shopping_advisor import WardrobeShoppingAdvisor
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex


def _item(name: str, category: str, color: str | None = None) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=uuid4(),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


def _index(*items: WardrobeItemContext) -> WardrobeIndex:
    from app.ai.recommendation.engine_buckets import engine_bucket

    garments = tuple(
        IndexedGarment(item=item, bucket=engine_bucket(item.category, item.name))
        for item in items
    )
    return WardrobeIndex(
        user_id=uuid4(),
        version_token="v1",
        garments=garments,
        total_items=len(garments),
    )


class TestWardrobeShoppingAdvisor:
    def test_builds_recommendations_from_shopping_priorities(self) -> None:
        report = WardrobeShoppingAdvisor().build_report(
            _index(
                _item("White Shirt", "tops", "white"),
                _item("Blue Shirt", "tops", "blue"),
                _item("Navy Trousers", "pants", "navy"),
                _item("Black Trousers", "pants", "black"),
            )
        )

        assert report.shopping_recommendations
        assert report.shopping_recommendations[0].generated_from == ["wardrobe_intelligence"]
        assert "reviewed your wardrobe balance" in report.narrative.lower()

    def test_empty_wardrobe_returns_foundational_advice(self) -> None:
        report = WardrobeShoppingAdvisor().build_report(
            WardrobeIndex(
                user_id=uuid4(),
                version_token="v1",
                garments=(),
                total_items=0,
            )
        )

        assert not report.shopping_recommendations
        assert "empty" in report.narrative.lower()
