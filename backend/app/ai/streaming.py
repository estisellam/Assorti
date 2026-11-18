"""SSE helpers for streaming Adèle replies."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass

import anyio
from fastapi.responses import StreamingResponse

from app.ai.cancellation import RequestScopedIterator

from app.ai.schemas.message import SendMessageResponse


@dataclass(frozen=True)
class AdelleStreamEvent:
    """One server-sent event emitted during a streaming Adèle turn."""

    kind: str
    text: str | None = None
    response: SendMessageResponse | None = None
    request_id: str | None = None


def extract_assistant_message_prefix(buffer: str) -> str:
    """Return the assistant_message string decoded so far from partial JSON."""
    marker = '"assistant_message"'
    start = buffer.find(marker)
    if start < 0:
        return ""
    rest = buffer[start + len(marker) :]
    index = 0
    while index < len(rest) and rest[index] in " \t\n\r":
        index += 1
    if index >= len(rest) or rest[index] != ":":
        return ""
    index += 1
    while index < len(rest) and rest[index] in " \t\n\r":
        index += 1
    if index >= len(rest) or rest[index] != '"':
        return ""
    index += 1
    chars: list[str] = []
    while index < len(rest):
        char = rest[index]
        if char == "\\":
            if index + 1 >= len(rest):
                break
            nxt = rest[index + 1]
            simple = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/"}
            if nxt in simple:
                chars.append(simple[nxt])
                index += 2
                continue
            if nxt == "u" and index + 5 < len(rest):
                hex_digits = rest[index + 2 : index + 6]
                try:
                    chars.append(chr(int(hex_digits, 16)))
                except ValueError:
                    break
                index += 6
                continue
            break
        if char == '"':
            break
        chars.append(char)
        index += 1
    return "".join(chars)


def format_sse(event: AdelleStreamEvent) -> bytes:
    """Serialize an Adèle stream event as UTF-8 SSE bytes."""
    if event.kind == "token":
        payload = {"text": event.text or "", "request_id": event.request_id}
    elif event.kind == "done" and event.response is not None:
        payload = event.response.model_dump(mode="json")
        payload["request_id"] = event.request_id
    elif event.kind == "cancelled":
        payload = {"stage": event.text or "cancelled", "request_id": event.request_id}
    elif event.kind == "error":
        payload = {"message": event.text or "Adèle could not complete this reply.", "request_id": event.request_id}
    else:
        payload = {"stage": event.text or event.kind, "request_id": event.request_id}
    encoded = json.dumps(payload, default=str)
    return f"event: {event.kind}\ndata: {encoded}\n\n".encode("utf-8")


def iter_sse_bytes(events: Iterator[AdelleStreamEvent]) -> Iterator[bytes]:
    """Yield SSE-framed bytes for StreamingResponse."""
    try:
        for event in events:
            yield format_sse(event)
    finally:
        close = getattr(events, "close", None)
        if close is not None:
            close()


class CancellableStreamingResponse(StreamingResponse):
    """Own sync generator context, disconnect signalling and joined cleanup.

    A single receive listener is used on both older and newer ASGI specs. Merely
    waiting for send() to fail cannot interrupt a queued next() with no output.
    """

    def __init__(self, content, **kwargs) -> None:
        self._owned_iterator = RequestScopedIterator(content)
        super().__init__(self._owned_iterator, **kwargs)

    async def __call__(self, scope, receive, send) -> None:
        try:
            async with anyio.create_task_group() as group:
                async def disconnect():
                    while True:
                        message = await receive()
                        if message["type"] == "http.disconnect":
                            self._owned_iterator.cancel()
                            group.cancel_scope.cancel()
                            return

                group.start_soon(disconnect)
                try:
                    await self.stream_response(send)
                except OSError:
                    # ASGI 2.4+ may report disconnect as a failed send instead.
                    self._owned_iterator.cancel()
                finally:
                    self._owned_iterator.cancel()
                    group.cancel_scope.cancel()
        finally:
            # Signal first, then wait for any active next() before close(). Never
            # close a running generator or abandon its thread/owned lock.
            self._owned_iterator.cancel()
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(self._owned_iterator.close)
                close_body = getattr(self.body_iterator, "aclose", None)
                if close_body is not None:
                    await close_body()
        if self.background is not None:
            await self.background()
