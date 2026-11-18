"""Tests for wardrobe item compatibility advisor."""

from uuid import uuid4

from app.ai.schemas.item_evaluation import ItemEvaluationMetadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.services.wardrobe_item_compatibility_advisor import WardrobeItemCompatibilityAdvisor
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


class TestWardrobeItemCompatibilityAdvisor:
    def test_analyzes_candidate_against_index(self) -> None:
        report = WardrobeItemCompatibilityAdvisor().build_report(
            candidate=ItemEvaluationMetadata(
                category="Tops",
                color="white",
                description="White linen shirt",
            ),
            wardrobe_index=_index(
                _item("Navy Tee", "Tops", "navy"),
                _item("Black Pants", "Trousers", "black"),
            ),
        )

        assert report.verdict in {"buy", "consider", "skip"}
        assert report.pairing_count >= 0
        assert "wardrobe" in report.narrative.lower()

    def test_detects_similar_owned_items(self) -> None:
        report = WardrobeItemCompatibilityAdvisor().build_report(
            candidate=ItemEvaluationMetadata(
                category="Tops",
                color="navy",
                description="Navy tee",
            ),
            wardrobe_index=_index(
                _item("Navy Tee", "Tops", "navy"),
                _item("Navy Tee 2", "Tops", "navy"),
                _item("Black Pants", "Trousers", "black"),
            ),
        )

        assert report.verdict == "skip"
        assert report.similar_owned_items
