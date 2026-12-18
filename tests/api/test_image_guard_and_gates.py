"""Regression tests for the December 2026 audit fixes."""

import io
from types import SimpleNamespace

import pytest
from PIL import Image

from app.core.exceptions import InvalidImageTypeError
from app.utils.image_guard import MAX_IMAGE_PIXELS, open_upload_image


def _encode(fmt: str, size=(40, 40), mode="RGB") -> bytes:
    buffer = io.BytesIO()
    Image.new(mode, size, 0).save(buffer, fmt)
    return buffer.getvalue()


@pytest.mark.parametrize("fmt", ["PNG", "JPEG", "WEBP"])
def test_allowed_formats_open(fmt):
    with open_upload_image(_encode(fmt)) as image:
        assert image.size == (40, 40)


@pytest.mark.parametrize("fmt,mode", [("TIFF", "RGB"), ("GIF", "P"), ("BMP", "RGB")])
def test_other_formats_are_rejected(fmt, mode):
    with pytest.raises(InvalidImageTypeError):
        open_upload_image(_encode(fmt, mode=mode))


def test_oversized_dimensions_are_rejected_before_decode():
    side = int(MAX_IMAGE_PIXELS**0.5) + 50
    with pytest.raises(InvalidImageTypeError):
        open_upload_image(_encode("PNG", size=(side, side), mode="1"))


def test_garbage_bytes_are_rejected():
    with pytest.raises(InvalidImageTypeError):
        open_upload_image(b"not an image")


def test_batch_strip_metadata_uses_the_guard():
    from app.ai.batch_upload.stages import strip_metadata

    with pytest.raises(InvalidImageTypeError):
        strip_metadata(_encode("TIFF"))
    assert strip_metadata(_encode("JPEG"))[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize(
    "module",
    ["categories", "calendar_entries", "calendar_events", "recommendations"],
)
def test_unconsented_account_gets_403_on_every_route(module):
    from importlib import import_module

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.core.dependencies import get_current_user
    from app.core.exception_handlers import app_error_handler
    from app.core.exceptions import AppError

    router = import_module(f"app.api.{module}").router
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.add_exception_handler(AppError, app_error_handler)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(terms_accepted_at=None)
    client = TestClient(app)
    paths = [route for route in router.routes if "GET" in route.methods and "{" not in route.path]
    if not paths:
        paths = [route for route in router.routes if "{" not in route.path]
    assert paths
    route = paths[0]
    method = sorted(route.methods)[0]
    response = client.request(method, f"/api/v1{route.path}", json={})
    assert response.status_code == 403


def test_weather_is_rate_limited(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api.weather import router
    from app.core import rate_limit
    from app.core.dependencies import require_terms_accepted
    from app.services import weather_service as ws

    rate_limit._hits.clear()
    monkeypatch.setattr(rate_limit.settings, "rate_limit_enabled", True)
    monkeypatch.setattr(
        "app.api.weather.weather_service",
        SimpleNamespace(get_current=lambda city: ws.WeatherSnapshot(city, 1.0, "clear")),
    )
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[require_terms_accepted] = lambda: SimpleNamespace(
        style_preferences={"profile": {"city": "Lyon"}}
    )
    client = TestClient(app)
    codes = [client.get("/api/v1/weather").status_code for _ in range(31)]
    assert codes[:30] == [200] * 30
    assert codes[30] == 429
    rate_limit._hits.clear()


def test_weather_cache_evicts_only_the_oldest_entry():
    from app.services import weather_service as ws

    service = ws.WeatherService()
    service._fetch = lambda city: ws.WeatherSnapshot(city, 1.0, "clear")  # type: ignore[method-assign]
    for index in range(ws.MAX_CACHE_ENTRIES + 1):
        service.get_current(f"city-{index}")
    assert len(service._cache) == ws.MAX_CACHE_ENTRIES
    assert "city-0" not in service._cache
    assert f"city-{ws.MAX_CACHE_ENTRIES}" in service._cache
