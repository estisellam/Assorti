"""Provider factory configuration."""

from types import SimpleNamespace

import pytest

from app.ai.providers.exceptions import ProviderNotConfiguredError
from app.ai.providers.factory import build_fashion_fallback, build_fashion_provider, build_vision_provider
from app.ai.providers.fashion_deterministic import DeterministicFashionProvider
from app.ai.providers.fashion_ollama import OllamaFashionProvider
from app.ai.providers.vision_ollama import OllamaVisionProvider
from app.ai.providers.vision_remote import RemoteVisionProvider


def _settings(**kwargs):
    base = {
        "vision_provider": "none",
        "fashion_reasoning_provider": "deterministic",
        "fashion_reasoning_fallback": "deterministic",
        "ollama_vision_model": "",
        "ollama_model": "llama3.2",
        "remote_vision_url": "",
        "remote_fashion_url": "",
        "remote_ai_api_key": "",
    }
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_vision_none_when_disabled() -> None:
    assert build_vision_provider(_settings(vision_provider="none"), object()) is None


def test_vision_ollama_requires_model() -> None:
    assert build_vision_provider(_settings(vision_provider="ollama", ollama_vision_model=""), object()) is None
    provider = build_vision_provider(
        _settings(vision_provider="ollama", ollama_vision_model="llama3.2-vision"),
        object(),
    )
    assert isinstance(provider, OllamaVisionProvider)


def test_vision_remote_stub() -> None:
    provider = build_vision_provider(_settings(vision_provider="remote"), object())
    assert isinstance(provider, RemoteVisionProvider)


def test_fashion_deterministic_default() -> None:
    provider = build_fashion_provider(_settings(), object())
    assert isinstance(provider, DeterministicFashionProvider)


def test_fashion_ollama() -> None:
    provider = build_fashion_provider(
        _settings(fashion_reasoning_provider="ollama"),
        object(),
    )
    assert isinstance(provider, OllamaFashionProvider)


def test_unknown_fashion_provider() -> None:
    with pytest.raises(ProviderNotConfiguredError):
        build_fashion_provider(_settings(fashion_reasoning_provider="mystery"), object())


def test_fallback_only_when_configured() -> None:
    assert build_fashion_fallback(_settings(fashion_reasoning_fallback="")) is None
    assert isinstance(
        build_fashion_fallback(_settings(fashion_reasoning_fallback="deterministic")),
        DeterministicFashionProvider,
    )
