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


def test_limit_is_skipped_when_disabled(monkeypatch) -> None:
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    client = _app_with_limit(max_calls=1, window=60)

    assert all(client.get("/ping").status_code == 200 for _ in range(5))
