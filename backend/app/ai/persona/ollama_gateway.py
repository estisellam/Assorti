"""Ollama HTTP gateway implementation."""

import logging
from typing import Any

import httpx

from app.ai.gateway.base import LLMCompletionRequest, LLMGateway, LLMMessage
from app.ai.gateway.exceptions import (
    LLMConnectionError,
    LLMResponseError,
    LLMTimeoutError,
)

logger = logging.getLogger(__name__)


class OllamaGateway:
    """Communicates with a local or remote Ollama instance."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: int,
        num_ctx: int = 8192,
        client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._num_ctx = num_ctx
        self._client = client or httpx.Client(timeout=httpx.Timeout(max(timeout_seconds, 180), connect=10.0))

    def complete(self, request: LLMCompletionRequest) -> str:
        """Send a chat completion request to Ollama."""
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_ctx": self._num_ctx,
            },
        }
        if request.response_format != "text":
            payload["format"] = "json"
        if request.max_output_tokens is not None:
            payload["options"]["num_predict"] = request.max_output_tokens

        try:
            response = self._client.post(
                f"{self._base_url}/api/chat",
                json=payload,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError() from exc
        except httpx.HTTPError as exc:
            raise LLMConnectionError() from exc

        payload_json = response.json()
        content = self._extract_content(payload_json)
        timing = self._extract_timing(payload_json)
        logger.info(
            "ollama_gateway_complete model=%s response_length=%d "
            "prompt_eval_ms=%s eval_ms=%s total_ms=%s preview=%r",
            self._model,
            len(content),
            timing.get("prompt_eval_ms"),
            timing.get("eval_ms"),
            timing.get("total_ms"),
            content[:500],
        )
        logger.info(
            "ollama_gateway_timing model=%s prompt_eval_ms=%s eval_ms=%s "
            "total_ms=%s load_ms=%s prompt_eval_count=%s eval_count=%s",
            self._model,
            timing.get("prompt_eval_ms"),
            timing.get("eval_ms"),
            timing.get("total_ms"),
            timing.get("load_ms"),
            timing.get("prompt_eval_count"),
            timing.get("eval_count"),
        )
        return content

    @staticmethod
    def _ns_to_ms(value: Any) -> int | None:
        if not isinstance(value, (int, float)):
            return None
        return int(value / 1_000_000)

    @classmethod
    def _extract_timing(cls, payload: dict[str, Any]) -> dict[str, int | None]:
        """Extract Ollama non-stream timing fields (nanoseconds → milliseconds)."""
        return {
            "prompt_eval_ms": cls._ns_to_ms(payload.get("prompt_eval_duration")),
            "eval_ms": cls._ns_to_ms(payload.get("eval_duration")),
            "total_ms": cls._ns_to_ms(payload.get("total_duration")),
            "load_ms": cls._ns_to_ms(payload.get("load_duration")),
            "prompt_eval_count": (
                int(payload["prompt_eval_count"])
                if isinstance(payload.get("prompt_eval_count"), int)
                else None
            ),
            "eval_count": (
                int(payload["eval_count"])
                if isinstance(payload.get("eval_count"), int)
                else None
            ),
        }

    @staticmethod
    def _extract_content(payload: dict[str, Any]) -> str:
        message = payload.get("message")
        if not isinstance(message, dict):
            raise LLMResponseError("Missing message object in Ollama response.")

        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError("Missing assistant content in Ollama response.")

        return content.strip()

    def complete_with_image(
        self,
        request: LLMCompletionRequest,
        *,
        image_base64: str,
    ) -> str:
        """Send a chat completion request with a single base64-encoded image."""
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {
                    "role": message.role,
                    "content": message.content,
                    **(
                        {"images": [image_base64]}
                        if index == len(request.messages) - 1 and message.role == "user"
                        else {}
                    ),
                }
                for index, message in enumerate(request.messages)
            ],
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_ctx": self._num_ctx,
            },
        }
        if request.response_format != "text":
            payload["format"] = "json"
        if request.max_output_tokens is not None:
            payload["options"]["num_predict"] = request.max_output_tokens

        try:
            response = self._client.post(
                f"{self._base_url}/api/chat",
                json=payload,
            )
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError() from exc
        except httpx.HTTPError as exc:
            raise LLMConnectionError() from exc

        return self._extract_content(response.json())


def build_ollama_gateway(
    *,
    base_url: str,
    model: str,
    timeout_seconds: int,
    num_ctx: int = 8192,
) -> LLMGateway:
    """Create an Ollama gateway instance."""
    return OllamaGateway(
        base_url=base_url,
        model=model,
        timeout_seconds=timeout_seconds,
        num_ctx=num_ctx,
    )
