"""In-flight Adèle request cancellation (distinct from errors and timeouts)."""

from __future__ import annotations

import logging
import threading
import time
from contextvars import Context, ContextVar, copy_context
from dataclasses import dataclass, field
from uuid import UUID, uuid4

logger = logging.getLogger(__name__)

_active_by_conversation: dict[UUID, "PipelineCancellation"] = {}
_registry_lock = threading.Lock()
_erased_conversations: set[UUID] = set()
_current: ContextVar[PipelineCancellation | None] = ContextVar("adelle_cancellation", default=None)


class RequestCancelledError(Exception):
    """Raised when the user stops an in-progress Adèle request."""

    def __init__(self, stage: str, *, request_id: str) -> None:
        self.stage = stage
        self.request_id = request_id
        super().__init__(f"cancelled at {stage}")


@dataclass
class PipelineCancellation:
    """Mutable cancel flag for one conversation turn."""

    conversation_id: UUID
    request_id: str
    started_at: float = field(default_factory=time.perf_counter)
    stage: str = "start"
    _event: threading.Event = field(default_factory=threading.Event)

    def cancel(self, *, stage: str | None = None) -> None:
        if stage:
            self.stage = stage
        if not self._event.is_set():
            logger.info(
                "adelle_request_cancel_requested request_id=%s conversation_id=%s stage=%s",
                self.request_id,
                self.conversation_id,
                self.stage,
            )
        self._event.set()

    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def checkpoint(self, stage: str) -> None:
        self.stage = stage
        if self._event.is_set():
            elapsed_ms = int((time.perf_counter() - self.started_at) * 1000)
            logger.info(
                "adelle_request_cancelled request_id=%s conversation_id=%s stage=%s elapsed_ms=%d",
                self.request_id,
                self.conversation_id,
                stage,
                elapsed_ms,
            )
            raise RequestCancelledError(stage, request_id=self.request_id)


def begin_request(conversation_id: UUID, request_id: str | None = None) -> PipelineCancellation:
    """Register the active generation for a conversation, replacing any prior one."""
    token = request_id or str(uuid4())
    cancellation = PipelineCancellation(conversation_id=conversation_id, request_id=token)
    with _registry_lock:
        if conversation_id in _erased_conversations:
            cancellation.cancel(stage="account_erasure")
            cancellation.checkpoint("account_erasure")
        previous = _active_by_conversation.get(conversation_id)
        if previous is not None and previous.request_id != token:
            previous.cancel(stage="superseded")
        _active_by_conversation[conversation_id] = cancellation
    _current.set(cancellation)
    logger.info(
        "adelle_request_started request_id=%s conversation_id=%s",
        cancellation.request_id,
        conversation_id,
    )
    return cancellation


def end_request(cancellation: PipelineCancellation) -> None:
    """Drop the registry entry if it still matches this turn."""
    with _registry_lock:
        current = _active_by_conversation.get(cancellation.conversation_id)
        if current is cancellation:
            _active_by_conversation.pop(cancellation.conversation_id, None)
    _current.set(None)


def current_cancellation() -> PipelineCancellation | None:
    """Return the cancellation bound to this worker, if any."""
    return _current.get()


def active_request(conversation_id: UUID) -> PipelineCancellation | None:
    """Return the registered in-flight request for a conversation."""
    with _registry_lock:
        return _active_by_conversation.get(conversation_id)


def cancel_conversation_request(conversation_id: UUID, request_id: str | None = None) -> bool:
    """Mark the active request cancelled. Returns True when a matching run existed."""
    with _registry_lock:
        current = _active_by_conversation.get(conversation_id)
    if current is None:
        return False
    if request_id and current.request_id != request_id:
        return False
    current.cancel(stage="client_stop")
    return True


def checkpoint(stage: str, conversation_id: UUID | None = None) -> None:
    """Raise RequestCancelledError when the user has stopped this turn."""
    cancellation = _current.get()
    if cancellation is None and conversation_id is not None:
        cancellation = active_request(conversation_id)
    if cancellation is not None:
        cancellation.checkpoint(stage)


def erase_conversation_request(conversation_id: UUID) -> None:
    """Drop the application registry reference and fence delayed starts."""
    with _registry_lock:
        _erased_conversations.add(conversation_id)
        current = _active_by_conversation.pop(conversation_id, None)
        if current is not None:
            current.cancel(stage="account_erasure")


class RequestScopedIterator:
    """Advance/close one SSE iterator in one context, even on different workers.

    cancel() deliberately never waits for the advance lock: an in-flight next()
    may be blocked in gateway admission and needs this signal to return.
    """

    def __init__(self, iterator) -> None:
        self._iterator = iter(iterator)
        self._context = copy_context()
        self._context.run(_current.set, None)  # never inherit another turn's token
        self._advance_lock = threading.Lock()
        self._stopped = threading.Event()
        self._closed = False

    def __iter__(self):
        return self

    def cancel(self) -> None:
        self._stopped.set()
        cancellation = self._context.get(_current, None)
        if cancellation is not None:
            cancellation.cancel(stage="client_disconnect")

    def __next__(self):
        with self._advance_lock:
            if self._closed:
                raise StopIteration
            if self._stopped.is_set():
                self._close_locked()
                raise StopIteration
            try:
                chunk = self._context.run(next, self._iterator)
            except StopIteration:
                self._closed = True
                self._context = Context()
                self._iterator = iter(())
                raise
            except Exception as exc:
                from app.ai.gateway.exceptions import LLMCancelledError
                if not self._stopped.is_set() or not isinstance(exc, (RequestCancelledError, LLMCancelledError)):
                    raise
                # There is no client left to receive a cancellation event.
                self._close_locked()
                raise StopIteration from None
            if self._stopped.is_set():
                # Disconnect may have preceded registration during first next().
                self.cancel()
                self._close_locked()
                raise StopIteration
            return chunk

    def _close_locked(self) -> None:
        try:
            close = getattr(self._iterator, "close", None)
            if close is not None:
                self._context.run(close)
        finally:
            self._closed = True
            self._context = Context()
            self._iterator = iter(())

    def close(self) -> None:
        self.cancel()
        with self._advance_lock:
            if not self._closed:
                self._close_locked()
