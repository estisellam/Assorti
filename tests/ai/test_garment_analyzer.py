"""Tests for one-time garment metadata analysis."""

import json
import logging
from uuid import uuid4

import pytest

from app.ai.garment_analysis.analyzer import GarmentAnalyzer, VisionResponseTruncatedError
from app.models.category import Category
from app.models.clothing_item import ClothingItem


class _FakeGateway:
    """Returns a pre-canned raw vision JSON string, bypassing the real Ollama call."""

    def __init__(self, raw: dict) -> None:
        self._raw = raw

    def complete(self, request):  # pragma: no cover - vision-only path
        raise AssertionError("complete() should not be called")

    def complete_with_image(self, request, *, image_base64, model=None, timing=None):
        return json.dumps(self._raw)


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

    def test_a_skirt_with_an_out_of_vocab_subtype_still_resolves_to_bottom(self) -> None:
        """Regression for the owner-reported denim A-line midi skirt misclassified
        as Dresses: the model guessed bucket="dress" and an out-of-vocabulary
        subtype ("a_line_skirt"). The keyword safety net must still catch it."""
        raw = {
            "scene": "single_garment",
            "bucket": "dress",
            "subtype": "a_line_skirt",
            "color": "blue",
            "material": "denim",
            "length": "midi",
        }
        analyzer = GarmentAnalyzer(llm_gateway=_FakeGateway(raw), vision_model="qwen3-vl:2b-instruct")
        metadata = analyzer.analyze_item(_clothing_item(), image_bytes=b"fake-jpeg-bytes")
        assert metadata.engine_bucket == "bottom"

    def test_material_confidence_is_not_fabricated_when_the_model_omits_it(self) -> None:
        """The prompt never asked for a material confidence in this response
        (`conf` only covers bucket/color/heel); the parser must not invent one."""
        raw = {
            "scene": "single_garment",
            "bucket": "bottom",
            "subtype": "midi_skirt",
            "color": "blue",
            "material": "denim",
            "conf": {"bucket": 0.95, "color": 0.9},
        }
        analyzer = GarmentAnalyzer(llm_gateway=_FakeGateway(raw), vision_model="qwen3-vl:2b-instruct")
        metadata = analyzer.analyze_item(_clothing_item(), image_bytes=b"fake-jpeg-bytes")
        assert metadata.material == "denim"
        assert "material" not in metadata.field_confidence

    def test_a_real_model_reported_material_confidence_is_still_capped(self) -> None:
        raw = {
            "scene": "single_garment",
            "bucket": "top",
            "subtype": "shirt",
            "material": "cotton",
            "conf": {"bucket": 0.9, "material": 0.95},
        }
        analyzer = GarmentAnalyzer(llm_gateway=_FakeGateway(raw), vision_model="qwen3-vl:2b-instruct")
        metadata = analyzer.analyze_item(_clothing_item(), image_bytes=b"fake-jpeg-bytes")
        assert metadata.field_confidence["material"] == 0.55

    def test_new_taxonomy_fields_are_requested_normalized_and_surfaced(self) -> None:
        """silhouette/seasons/occasions/style/formality: all previously missing
        from the prompt entirely, now requested and parsed into the fields the
        review form pre-fills from."""
        raw = {
            "scene": "single_garment",
            "bucket": "bottom",
            "subtype": "midi_skirt",
            "color": "blue",
            "material": "denim",
            "silhouette": "a_line",
            "seasons": ["spring", "fall"],
            "occasions": ["casual", "work"],
            "style": "old_money",
            "formality": 5,
        }
        analyzer = GarmentAnalyzer(llm_gateway=_FakeGateway(raw), vision_model="qwen3-vl:2b-instruct")
        metadata = analyzer.analyze_item(_clothing_item(), image_bytes=b"fake-jpeg-bytes")
        assert metadata.silhouette == "a_line"
        assert metadata.suitable_seasons == ["spring", "fall"]
        assert metadata.occasions == ["casual", "work"]
        assert metadata.style_profiles[0].value == "old money"
        assert metadata.formality_score == 5
