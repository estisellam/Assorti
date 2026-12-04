"""Static checks for the production Compose file and Nginx config."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_prod_compose_takes_secrets_from_the_environment() -> None:
    text = _text("docker-compose.prod.yml")
    for name in (
        "SECRET_KEY",
        "POSTGRES_PASSWORD",
        "POSTGRES_USER",
        "POSTGRES_DB",
        "DATABASE_URL",
        "OLLAMA_BASE_URL",
        "CORS_ORIGINS",
        "PUBLIC_WEB_URL",
        "VITE_API_BASE_URL",
    ):
        assert "${" + name + ":?" in text
    assert "replace-with" not in text
    assert "/api/v1/health" in text


def test_nginx_serves_the_frontend_and_proxies_the_api() -> None:
    text = _text("nginx/nginx.conf")
    assert "location /api/" in text
    assert "proxy_pass http://$api_upstream" in text
    assert "location /uploads/" in text
    assert "try_files $uri $uri/ /index.html" in text
    assert "$uri" in text


def test_dockerfile_builds_backend_and_frontend() -> None:
    text = _text("Dockerfile")
    assert "AS frontend" in text
    assert "npm run build" in text
    assert "AS backend" in text
    assert "AS web" in text
    assert "VITE_API_BASE_URL" in text
    assert "prod-entrypoint.sh" in text
    assert "setpriv" in _text("deploy/prod-entrypoint.sh")
