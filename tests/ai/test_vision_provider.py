"""VisionProvider contracts and GarmentAnalyzer integration."""

from __future__ import annotations

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ai.garment_analysis.analyzer import GarmentAnalyzer
from app.ai.providers.exceptions import (
    ProviderNotConfiguredError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.ai.providers.vision import VisualExtraction
from app.ai.providers.vision_remote import RemoteVisionProvider


class _FakeVision:
    name = "fake"

    def __init__(self, payload: dict | Exception) -> None:
        self._payload = payload

    def extract(self, image_bytes: bytes) -> VisualExtraction:
        del image_bytes
        if isinstance(self._payload, Exception):
            raise self._payload
        return VisualExtraction(payload=self._payload, provider="fake", model="mock")


def test_compact_vision_success_via_provider() -> None:
    analyzer = GarmentAnalyzer(
        vision_provider=_FakeVision(
            {
                "scene": "single_garment",
                "bucket": "top",
                "color": "navy",
                "pattern": "stripe",
            }
        ),
        vision_model="unused",
    )
    meta = analyzer.analyze_image_bytes(b"jpeg")
    assert meta.engine_bucket == "top"
    assert meta.primary_color == "navy"
    assert meta.pattern == "stripe"
    assert meta.analysis_provider == "fake"
    assert meta.vision_raw["bucket"] == "top"


def test_old_schema_still_normalizes() -> None:
    analyzer = GarmentAnalyzer(
        vision_provider=_FakeVision(
            {
                "scene_type": "single_garment",
                "engine_bucket": "dress",
                "primary_color": "BLACK",
                "field_confidence": {"engine_bucket": 0.9},
            }
        )
    )
    meta = analyzer.analyze_image_bytes(b"x")
    assert meta.engine_bucket == "dress"
    assert meta.primary_color == "black"


def test_malformed_provider_raises_on_item() -> None:
    class Broken:
        name = "broken"

        def extract(self, image_bytes: bytes) -> VisualExtraction:
            raise json.JSONDecodeError("bad", "x", 0)

    analyzer = GarmentAnalyzer(vision_provider=Broken(), vision_model="x")
    item = SimpleNamespace(
        id=uuid4(),
        tags=[],
        season=None,
        occasion=None,
        color="green",
        category=SimpleNamespace(name="Top"),
    )
    with pytest.raises(json.JSONDecodeError):
        analyzer.analyze_item(item, image_bytes=b"abc")


def test_timeout_raises_on_item() -> None:
    analyzer = GarmentAnalyzer(
        vision_provider=_FakeVision(ProviderTimeoutError("fake")),
        vision_model="x",
    )
    item = SimpleNamespace(
        id=uuid4(),
        tags=[],
        season=None,
        occasion=None,
        color="red",
        category=SimpleNamespace(name="Dress"),
    )
    with pytest.raises(ProviderTimeoutError):
        analyzer.analyze_item(item, image_bytes=b"abc")


def test_unavailable_raises_on_item() -> None:
    analyzer = GarmentAnalyzer(
        vision_provider=_FakeVision(ProviderUnavailableError("fake")),
        vision_model="x",
    )
    item = SimpleNamespace(
        id=uuid4(),
        tags=[],
        season=None,
        occasion=None,
        color="navy",
        category=SimpleNamespace(name="Top"),
    )
    with pytest.raises(ProviderUnavailableError):
        analyzer.analyze_item(item, image_bytes=b"abc")


def test_remote_vision_is_not_configured() -> None:
    with pytest.raises(ProviderNotConfiguredError):
        RemoteVisionProvider().extract(b"img")
