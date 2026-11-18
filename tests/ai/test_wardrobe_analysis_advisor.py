"""Tests for deterministic wardrobe analysis advisor."""

from uuid import uuid4

from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.services.wardrobe_analysis_advisor import WardrobeAnalysisAdvisor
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


def test_build_report_uses_wardrobe_intelligence_insights() -> None:
    """Wardrobe analysis narrative reflects deterministic intelligence signals."""
    report = WardrobeAnalysisAdvisor().build_report(
        _index(
            _item("White Tee", "tops", "white"),
            _item("White Shirt", "tops", "white"),
            _item("Ivory Blouse", "tops", "white"),
            _item("Black Trousers", "pants", "black"),
            _item("Loafers", "shoes", "black"),
        )
    )

    assert report.analysis.total_items == 5
    assert report.gap_entries
    assert report.shopping_recommendations
    assert "5 catalogued pieces" in report.narrative
    assert any("wardrobe_intelligence" in rec.generated_from for rec in report.shopping_recommendations)


def test_capsule_request_adds_capsule_guidance() -> None:
    """Capsule requests include capsule-specific guidance in the narrative."""
    report = WardrobeAnalysisAdvisor().build_report(
        _index(
            _item("White Tee", "tops", "white"),
            _item("Black Trousers", "pants", "black"),
            _item("Loafers", "shoes", "black"),
            _item("Blazer", "outerwear", "navy"),
        ),
        user_message="Help me build a refined capsule wardrobe from what I already own.",
    )

    assert "Capsule direction:" in report.narrative
