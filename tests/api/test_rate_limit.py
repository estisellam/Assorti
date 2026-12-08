"""Login and chat endpoints reject bursts from one client with 429."""

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.config.settings import settings
from app.core import rate_limit


def _app_with_limit(max_calls: int, window: int) -> TestClient:
    app = FastAPI()

    @app.get("/ping", dependencies=[Depends(rate_limit.limit("ping", max_calls, window))])
    def ping() -> dict[str, str]:
        return {"ok": "yes"}

    return TestClient(app)


def test_limit_allows_up_to_max_then_returns_429(monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    client = _app_with_limit(max_calls=2, window=60)

    assert client.get("/ping").status_code == 200
    assert client.get("/ping").status_code == 200
    blocked = client.get("/ping")
    assert blocked.status_code == 429
    assert blocked.headers["Retry-After"] == "60"


def test_limit_keeps_the_proxy_appended_hop_and_drops_spoofed_ones(monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "forwarded_allow_ips", "testclient")
    rate_limit._hits.clear()
    client = _app_with_limit(max_calls=1, window=60)

    first = client.get("/ping", headers={"X-Forwarded-For": "203.0.113.9, 198.51.100.10"})
    spoofed_same_client = client.get(
        "/ping", headers={"X-Forwarded-For": "198.51.100.8, 198.51.100.10"}
    )
    other_client = client.get("/ping", headers={"X-Forwarded-For": "203.0.113.9, 198.51.100.11"})

    assert first.status_code == 200
    assert spoofed_same_client.status_code == 429
    assert other_client.status_code == 200


def test_limit_ignores_forwarded_hops_from_an_untrusted_peer(monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "forwarded_allow_ips", "172.28.0.10")
    rate_limit._hits.clear()
    client = _app_with_limit(max_calls=1, window=60)

    assert client.get("/ping", headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 200
    assert client.get("/ping", headers={"X-Forwarded-For": "198.51.100.10"}).status_code == 429


def test_limit_is_skipped_when_disabled(monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    client = _app_with_limit(max_calls=1, window=60)

    assert all(client.get("/ping").status_code == 200 for _ in range(5))
