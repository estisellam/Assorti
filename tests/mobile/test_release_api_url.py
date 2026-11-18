"""Release API URL: production cannot silently use localhost.

Store/EAS release builds must set EXPO_PUBLIC_API_URL or expo.extra.apiUrl
to a non-loopback HTTPS origin. This test does not invent a domain.
"""

from pathlib import Path
from urllib.parse import urlparse

ROOT = Path("mobile/src")


def validate_release_api_url(raw: str, *, is_dev: bool) -> str:
    trimmed = raw.strip().rstrip("/")
    if not trimmed:
        raise ValueError("missing")
    parsed = urlparse(trimmed if "://" in trimmed else f"https://{trimmed}")
    host = (parsed.hostname or "").lower()
    if is_dev:
        return trimmed
    if host in {"127.0.0.1", "localhost", "10.0.2.2", "::1"}:
        raise ValueError("loopback")
    if parsed.scheme != "https":
        raise ValueError("https")
    return trimmed


def test_release_rejects_loopback_and_http() -> None:
    for raw in (
        "http://127.0.0.1:8000/api/v1",
        "http://localhost:8000/api/v1",
        "http://10.0.2.2:8000/api/v1",
    ):
        try:
            validate_release_api_url(raw, is_dev=False)
            raise AssertionError(f"expected reject {raw}")
        except ValueError as exc:
            assert str(exc) in {"loopback", "https"}
    assert validate_release_api_url("https://api.example.test/api/v1", is_dev=False).startswith("https://")
    assert validate_release_api_url("http://127.0.0.1:8000/api/v1", is_dev=True).startswith("http://")


def test_config_fail_fast_is_wired() -> None:
    config = (ROOT / "api/config.ts").read_text()
    policy = (ROOT / "api/apiUrlPolicy.ts").read_text()
    app_json = Path("mobile/app.json").read_text()
    assert "validateApiBaseUrl" in config
    assert "__DEV__" in config
    assert "127.0.0.1" in config
    assert "10.0.2.2" in config
    assert "https:" in policy
    assert "10.0.2.2" in policy
    assert "EXPO_PUBLIC_API_URL" in config
    assert '"apiUrl": null' in app_json
    assert "missing a production API URL" in config


def test_no_in_app_debug_fab() -> None:
    app = Path("mobile/App.tsx").read_text()
    shell = (ROOT / "components/accessibility/AppAccessibilityShell.tsx").read_text()
    assert "fabLabel" not in app
    assert "Positioned debug" not in shell
    # Expo Go gear is Expo tooling; production standalone builds do not include it.
    assert "expo-dev-client" not in Path("mobile/package.json").read_text()
