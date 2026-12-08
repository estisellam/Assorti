"""The VPS script installs Ollama and the health script checks both sides."""

from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]


def _text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_setup_script_pulls_gemma_and_sets_the_production_url() -> None:
    script = _text("scripts/setup_vps_ollama.sh")
    url = "http://ollama.internal:11434"
    assert "gemma3:4b" in script
    assert "https://ollama.com/install.sh" in script
    assert url in script
    assert "OLLAMA_BASE_URL" in script
    assert urlparse(url).hostname not in {"ollama", "host.docker.internal"}
    assert "ollama.internal:host-gateway" in _text("docker-compose.prod.yml")
    assert url in _text(".env.example")
    assert "OLLAMA_HOST=127.0.0.1:11434" in script
    assert "ufw --force enable" in script
    assert "0.0.0.0:11434" not in script


def test_setup_vps_installs_docker_clones_repo_and_checks_both_endpoints() -> None:
    script = _text("scripts/setup_vps.sh")
    assert "https://get.docker.com" in script
    assert "git clone" in script
    assert ".env.example" in script
    assert "gemma3:4b" in script
    assert "24.04" in script
    assert "/api/v1/health" in script
    assert "127.0.0.1:11434" in script
    assert "setup_vps.sh" in _text("README.md")


def test_health_script_checks_backend_and_ollama() -> None:
    script = _text("scripts/check_vps_health.sh")
    assert "/api/v1/health" in script
    assert "/api/tags" in script
    assert "gemma3:4b" in script
    assert "OLLAMA_BASE_URL" in script
