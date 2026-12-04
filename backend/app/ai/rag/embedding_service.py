"""Local embedding generation through Ollama."""

from __future__ import annotations

import hashlib
import logging
from typing import Protocol

import httpx

from app.ai.gateway.exceptions import (
    LLMConnectionError,
    LLMResponseError,
    LLMTimeoutError,
)
from app.ai.gateway.ollama_gateway import ollama_http_timeout, ollama_inference

logger = logging.getLogger(__name__)


class EmbeddingService(Protocol):
    """Embedding provider used by the RAG pipeline."""

    def embed(self, text: str) -> tuple[float, ...]:
        """Return an embedding vector for a single text input."""


class OllamaEmbeddingService:
    """Generate embeddings through a local Ollama instance."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: int,
        client: httpx.Client | None = None,
        cache_size: int = 512,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._client = client or httpx.Client(timeout=ollama_http_timeout(timeout_seconds))
        self._cache: dict[str, tuple[float, ...]] = {}
        self._cache_size = cache_size

    def embed(self, text: str) -> tuple[float, ...]:
        """Return an embedding vector for the supplied text."""
        normalized = text.strip()
        cache_key = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        cached = self._cache.get(cache_key)
        if cached is not None:
            logger.debug("embedding_cache_hit key=%s...", cache_key[:12])
            return cached

        payload = {"model": self._model, "prompt": normalized}
        try:
            with ollama_inference(
                self._base_url,
                purpose="embedding",
                hold_seconds=float(ollama_http_timeout(self._timeout_seconds).read),
            ):
                response = self._client.post(f"{self._base_url}/api/embeddings", json=payload)
                response.raise_for_status()
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise LLMConnectionError() from exc
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError() from exc
        except httpx.HTTPError as exc:
            raise LLMConnectionError() from exc

        embedding = response.json().get("embedding")
        if not isinstance(embedding, list) or not embedding:
            raise LLMResponseError("Missing embedding vector in Ollama response.")

        vector = tuple(float(value) for value in embedding)
        self._store_cache(cache_key, vector)
        logger.debug("embedding_cache_miss key=%s...", cache_key[:12])
        return vector

    def _store_cache(self, key: str, vector: tuple[float, ...]) -> None:
        if len(self._cache) >= self._cache_size:
            oldest = next(iter(self._cache))
            del self._cache[oldest]
        self._cache[key] = vector


def build_ollama_embedding_service(
    *,
    base_url: str,
    model: str,
    timeout_seconds: int,
) -> OllamaEmbeddingService:
    """Create an Ollama-backed embedding service."""
    return OllamaEmbeddingService(
        base_url=base_url,
        model=model,
        timeout_seconds=timeout_seconds,
    )
