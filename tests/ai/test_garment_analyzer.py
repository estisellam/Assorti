"""Tests for one-time garment metadata analysis."""

from uuid import uuid4

from app.ai.garment_analysis.analyzer import GarmentAnalyzer
from app.models.category import Category
from app.models.clothing_item import ClothingItem


def _clothing_item(**overrides: object) -> ClothingItem:
    category = Category(id=uuid4(), name="Sweater", slug="sweater")
    item = ClothingItem(
        id=uuid4(),
        user_id=uuid4(),
        category_id=category.id,
        name="Heart Sweater",
        color="white",
        season="winter",
        occasion="casual",
        tags=["casual", "knit"],
        category=category,
    )
    for key, value in overrides.items():
        setattr(item, key, value)
    return item


class TestGarmentAnalyzer:
    """Legacy and fallback garment analysis."""

    def test_analyze_from_legacy_fields_without_gateway(self) -> None:
        analyzer = GarmentAnalyzer(llm_gateway=None)
        metadata = analyzer.analyze_item(_clothing_item())
        assert metadata.primary_color == "white"
        assert "winter" in metadata.suitable_seasons
        assert metadata.analysis_model == "legacy_fields"

    def test_analyze_does_not_require_image_when_gateway_missing(self) -> None:
        analyzer = GarmentAnalyzer(llm_gateway=None)
        metadata = analyzer.analyze_item(_clothing_item())
        assert metadata.category == "Sweater"

    def test_image_bytes_without_vision_raises(self) -> None:
        analyzer = GarmentAnalyzer(llm_gateway=None)
        try:
            analyzer.analyze_item(_clothing_item(), image_bytes=b"fake")
            raise AssertionError("expected unavailable vision")
        except RuntimeError:
            pass
