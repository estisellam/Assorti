"""Ollama-backed VisionProvider. Chat model stays separate."""

from __future__ import annotations

import json
import logging

from app.ai.garment_analysis.analyzer import (
    VISION_PROMPT_VERSION,
    _parse_json_object,
    _vision_request,
)
from app.ai.gateway.base import LLMGateway
from app.ai.gateway.exceptions import LLMConnectionError, LLMResponseError, LLMTimeoutError
from app.ai.providers.exceptions import (
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.ai.providers.vision import VisualExtraction, VisionProvider

logger = logging.getLogger(__name__)


class OllamaVisionProvider:
    """Uses complete_with_image. Never logs base64 payloads."""

    name = "ollama"

    def __init__(self, gateway: LLMGateway, *, model: str, keep_alive: str = "5m") -> None:
        self._gateway = gateway
        self._model = model
        self._keep_alive = keep_alive

    def extract(self, image_bytes: bytes) -> VisualExtraction:
        if not self._model.strip():
            raise ProviderUnavailableError("ollama-vision")
        if not hasattr(self._gateway, "complete_with_image"):
            raise ProviderUnavailableError("ollama-vision")
        import base64

        image_b64 = base64.b64encode(image_bytes).decode("ascii")
        try:
            raw = self._gateway.complete_with_image(  # type: ignore[attr-defined]
                _vision_request(),
                image_base64=image_b64,
                model=self._model,
                keep_alive=self._keep_alive,
            )
        except LLMTimeoutError as exc:
            raise ProviderTimeoutError("ollama-vision") from exc
        except LLMConnectionError as exc:
            raise ProviderUnavailableError("ollama-vision") from exc
        except LLMResponseError as exc:
            raise ProviderResponseError("ollama-vision") from exc
        try:
            payload = _parse_json_object(raw)
        except json.JSONDecodeError as exc:
            raise ProviderResponseError("ollama-vision", "malformed JSON") from exc
        logger.info(
            "vision_extract_ok provider=ollama model=%s bytes=%s",
            self._model,
            len(image_bytes),
        )
        return VisualExtraction(
            payload=payload,
            provider=self.name,
            model=self._model,
            prompt_version=VISION_PROMPT_VERSION,
            raw_text=raw if len(raw) < 4000 else None,
        )


def as_vision_provider(gateway: LLMGateway, model: str, keep_alive: str = "5m") -> VisionProvider:
    return OllamaVisionProvider(gateway, model=model, keep_alive=keep_alive)
