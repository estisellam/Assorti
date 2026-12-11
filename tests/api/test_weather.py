"""Weather endpoint and service behaviour (network is mocked)."""

from types import SimpleNamespace

import httpx
from app.api.weather import router
from app.core.dependencies import require_terms_accepted
from app.services import weather_service as ws
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _mock_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def _ok_handler(request: httpx.Request) -> httpx.Response:
    if "geocoding" in request.url.host:
        return httpx.Response(200, json={"results": [{"name": "Lyon", "latitude": 45.7, "longitude": 4.8}]})
    return httpx.Response(200, json={"current": {"temperature_2m": 12.34, "weather_code": 61}})


def test_service_returns_snapshot_and_caches():
    calls = []

    def handler(request):
        calls.append(request.url.host)
        return _ok_handler(request)

    service = ws.WeatherService(client=_mock_client(handler))
    first = service.get_current("Lyon")
    second = service.get_current("lyon")
    assert first == ws.WeatherSnapshot(city="Lyon", temperature_c=12.3, condition="rain")
    assert second == first
    assert len(calls) == 2


def test_service_returns_none_on_failure_and_unknown_city():
    failing = ws.WeatherService(client=_mock_client(lambda r: httpx.Response(500)))
    assert failing.get_current("Lyon") is None
    empty = ws.WeatherService(client=_mock_client(lambda r: httpx.Response(200, json={})))
    assert empty.get_current("Nowhere") is None
    assert empty.get_current("   ") is None


def _client(style_preferences, monkeypatch):
    user = SimpleNamespace(style_preferences=style_preferences)
    app = FastAPI()
    app.include_router(router, prefix="/api/v1")
    app.dependency_overrides[require_terms_accepted] = lambda: user
    monkeypatch.setattr(
        "app.api.weather.weather_service",
        SimpleNamespace(get_current=lambda city: ws.WeatherSnapshot(city, 20.0, "clear")),
    )
    return TestClient(app)


def test_endpoint_unavailable_without_city(monkeypatch):
    body = _client({"profile": {"city": ""}}, monkeypatch).get("/api/v1/weather").json()
    assert body["available"] is False


def test_endpoint_returns_weather_for_profile_city(monkeypatch):
    body = _client({"profile": {"city": "Lyon"}}, monkeypatch).get("/api/v1/weather").json()
    assert body == {"available": True, "city": "Lyon", "temperature_c": 20.0, "condition": "clear"}
