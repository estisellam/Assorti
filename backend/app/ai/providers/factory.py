"""Resolve Vision and Fashion providers from settings. No silent remote↔local swap."""

from __future__ import annotations

from app.ai.gateway.base import LLMGateway
from app.ai.providers.exceptions import ProviderNotConfiguredError
from app.ai.providers.fashion import FashionReasoningProvider
from app.ai.providers.fashion_deterministic import DeterministicFashionProvider
from app.ai.providers.fashion_ollama import OllamaFashionProvider
from app.ai.providers.fashion_remote import RemoteFashionProvider
from app.ai.providers.vision import VisionProvider
from app.ai.providers.vision_ollama import OllamaVisionProvider
from app.ai.providers.vision_remote import RemoteVisionProvider
from app.config.settings import Settings


def build_vision_provider(settings: Settings, gateway: LLMGateway | None) -> VisionProvider | None:
    choice = (settings.vision_provider or "none").strip().lower()
    if choice in {"", "none", "off"}:
        return None
    if choice == "ollama":
        if gateway is None or not (settings.ollama_vision_model or "").strip():
            return None
        return OllamaVisionProvider(
            gateway,
            model=settings.ollama_vision_model,
            keep_alive=getattr(settings, "ollama_vision_keep_alive", "5m") or "5m",
        )
    if choice == "remote":
        return RemoteVisionProvider(
            endpoint=settings.remote_vision_url,
            api_key=settings.remote_ai_api_key,
        )
    raise ProviderNotConfiguredError(f"vision:{choice}")


def build_fashion_provider(settings: Settings, gateway: LLMGateway | None) -> FashionReasoningProvider:
    choice = (settings.fashion_reasoning_provider or "deterministic").strip().lower()
    if choice == "deterministic":
        return DeterministicFashionProvider()
    if choice == "ollama":
        if gateway is None:
            raise ProviderNotConfiguredError("ollama-fashion")
        return OllamaFashionProvider(gateway, model=settings.ollama_model)
    if choice == "remote":
        return RemoteFashionProvider(
            endpoint=settings.remote_fashion_url,
            api_key=settings.remote_ai_api_key,
        )
    raise ProviderNotConfiguredError(f"fashion:{choice}")


def build_fashion_fallback(settings: Settings) -> FashionReasoningProvider | None:
    choice = (settings.fashion_reasoning_fallback or "").strip().lower()
    if choice in {"", "none", "off"}:
        return None
    if choice == "deterministic":
        return DeterministicFashionProvider()
    return None
