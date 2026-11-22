"""Tests for one-time garment metadata analysis."""

import logging
from uuid import uuid4

import pytest

from app.ai.garment_analysis.analyzer import GarmentAnalyzer, VisionResponseTruncatedError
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

    def test_truncated_vision_response_raises_distinct_error_and_logs_clearly(self, caplog) -> None:
        """Mocked done_reason=length: the model's context/token budget cut the JSON off mid-object."""

        class TruncatingGateway:
            def complete(self, request):  # pragma: no cover - vision-only path
                raise AssertionError("complete() should not be called")

            def complete_with_image(self, request, *, image_base64, model=None, timing=None):
                self.last_vision_diagnostics = {
                    "truncation_confirmed": True,
                    "ollama_done_reason": "length",
                    "ollama_prompt_eval_count": 2004,
                    "ollama_eval_count": 256,
                }
                return '{"scene": "single_garment", "bucket": "top", "color": "bl'

        analyzer = GarmentAnalyzer(llm_gateway=TruncatingGateway(), vision_model="qwen3-vl:2b-instruct")

        with caplog.at_level(logging.ERROR):
            with pytest.raises(VisionResponseTruncatedError):
                analyzer.analyze_item(_clothing_item(), image_bytes=b"fake-jpeg-bytes")

        assert any(
            "garment_analysis_vision_truncated" in record.getMessage()
            for record in caplog.records
        )
