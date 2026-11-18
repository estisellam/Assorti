"""Shared helpers for streaming LLM completions."""

from __future__ import annotations

from collections.abc import Iterator

from app.ai.gateway.base import LLMCompletionRequest, LLMGateway


def iter_completion_chunks(
    gateway: LLMGateway,
    request: LLMCompletionRequest,
) -> Iterator[str]:
    """Yield text chunks from stream() when it returns strings; else one complete()."""
    stream_fn = getattr(gateway, "stream", None)
    if callable(stream_fn):
        try:
            streamed = stream_fn(request)
        except TypeError:
            streamed = None
        if streamed is not None:
            try:
                iterator = iter(streamed)
            except TypeError:
                iterator = None
            if iterator is not None:
                yielded = False
                for chunk in iterator:
                    if not isinstance(chunk, str):
                        break
                    if chunk:
                        yielded = True
                        yield chunk
                else:
                    if yielded:
                        return
    yield gateway.complete(request)
