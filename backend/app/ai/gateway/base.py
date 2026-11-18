"""LLM gateway contracts."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class LLMMessage:
    """Single message passed to an LLM provider."""

    role: str
    content: str


@dataclass(frozen=True)
class LLMCompletionRequest:
    """Request payload for an LLM completion."""

    messages: tuple[LLMMessage, ...]
    temperature: float = 0.4
    response_format: str | None = "json"
    max_output_tokens: int | None = None
    num_ctx: int | None = None
    timeout_seconds: float | None = None
    json_schema: dict[str, object] | None = None
    purpose: str = ""


class LLMGateway(Protocol):
    """Contract for external language model providers."""

    def complete(self, request: LLMCompletionRequest) -> str:
        """Return the assistant completion text for the supplied messages."""

    def stream(self, request: LLMCompletionRequest) -> Iterator[str]:
        """Yield incremental assistant text chunks, then finish."""
        yield self.complete(request)
