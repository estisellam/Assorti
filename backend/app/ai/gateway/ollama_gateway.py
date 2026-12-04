"""Ollama HTTP gateway implementation."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import queue
import threading
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import aclosing, contextmanager
from dataclasses import dataclass
from typing import Any, NoReturn

import httpx

from app.ai.gateway.base import LLMCompletionRequest, LLMGateway
from app.ai.gateway.exceptions import (
    LLMCancelledError,
    LLMConnectionError,
    LLMLockTimeoutError,
    LLMResponseError,
    LLMTimeoutError,
)

logger = logging.getLogger(__name__)

_CONNECT_TIMEOUT_SECONDS = 10.0
_MIN_READ_TIMEOUT_SECONDS = 180.0
_INFERENCE_LOCKS_GUARD = threading.Lock()
_INFERENCE_LOCKS_BY_BASE_URL: dict[str, threading.Lock] = {}


def ollama_http_timeout(timeout_seconds: float) -> httpx.Timeout:
    """Long read budget for large outfit prompts; bounded connect wait."""
    total = max(float(timeout_seconds), _MIN_READ_TIMEOUT_SECONDS)
    return httpx.Timeout(total, connect=_CONNECT_TIMEOUT_SECONDS)


def _shared_inference_lock(base_url: str) -> threading.Lock:
    """Serialize requests targeting the same Ollama server across gateway instances."""
    with _INFERENCE_LOCKS_GUARD:
        lock = _INFERENCE_LOCKS_BY_BASE_URL.get(base_url)
        if lock is None:
            lock = threading.Lock()
            _INFERENCE_LOCKS_BY_BASE_URL[base_url] = lock
        return lock


@dataclass
class _InferenceHolder:
    """In-flight owner of one shared Ollama lock."""

    thread: threading.Thread
    owner_ident: int
    purpose: str
    acquired_at: float
    deadline: float


_HOLDER_GUARD = threading.Lock()
_HOLDERS: dict[int, _InferenceHolder] = {}
_STREAM_END = object()


def _holder_for(lock: threading.Lock) -> _InferenceHolder | None:
    with _HOLDER_GUARD:
        return _HOLDERS.get(id(lock))


def _record_holder(lock: threading.Lock, *, purpose: str, hold_seconds: float) -> None:
    now = time.perf_counter()
    with _HOLDER_GUARD:
        _HOLDERS[id(lock)] = _InferenceHolder(
            thread=threading.current_thread(),
            owner_ident=threading.get_ident(),
            purpose=purpose or "unspecified",
            acquired_at=now,
            deadline=now + max(float(hold_seconds), 0.001),
        )


def _release_inference_lock(lock: threading.Lock) -> None:
    """Drop holder metadata, then release. Safe if this thread never recorded a holder."""
    with _HOLDER_GUARD:
        holder = _HOLDERS.get(id(lock))
        if holder is not None and holder.owner_ident == threading.get_ident():
            _HOLDERS.pop(id(lock), None)
    lock.release()


def _reclaim_abandoned_holder(lock: threading.Lock) -> None:
    """Release a lock whose owner thread died before its finally block."""
    with _HOLDER_GUARD:
        holder = _HOLDERS.get(id(lock))
        if holder is None or holder.thread.is_alive():
            return
        locked = getattr(lock, "locked", None)
        if not callable(locked):
            return
        if not locked():
            _HOLDERS.pop(id(lock), None)
            return
        _HOLDERS.pop(id(lock), None)
        logger.error(
            "ollama_inference_lock_abandoned purpose=%s held_ms=%d",
            holder.purpose,
            int((time.perf_counter() - holder.acquired_at) * 1000),
        )
        lock.release()


def _extend_wait_until(lock: threading.Lock, wait_until: float) -> tuple[float, _InferenceHolder | None]:
    """Keep a waiter alive for a healthy in-flight call instead of the short admission budget."""
    holder = _holder_for(lock)
    if holder is None or not holder.thread.is_alive():
        return wait_until, holder
    now = time.perf_counter()
    if holder.deadline > now:
        return max(wait_until, holder.deadline), holder
    return wait_until, holder


def _log_lock_timeout(lock: threading.Lock, *, started: float, purpose: str) -> None:
    holder = _holder_for(lock)
    held_ms = -1
    holder_purpose = "none"
    holder_alive = False
    if holder is not None:
        holder_purpose = holder.purpose
        holder_alive = holder.thread.is_alive()
        held_ms = int((time.perf_counter() - holder.acquired_at) * 1000)
    logger.info(
        "ollama_request_timeout stage=lock_wait waited_ms=%d purpose=%s "
        "holder_purpose=%s holder_alive=%s holder_held_ms=%d",
        int((time.perf_counter() - started) * 1000),
        purpose or "unspecified",
        holder_purpose,
        holder_alive,
        held_ms,
    )


def _acquire_inference_lock(
    lock: threading.Lock,
    *,
    lock_wait_timeout_seconds: float,
    purpose: str,
    hold_seconds: float,
    cancel: object | None,
    stop: threading.Event | None = None,
) -> int:
    """Acquire the shared lock, waiting out a live holder but not a stuck one.

    The configured lock-wait budget still bounds an anonymous or overdue hold.
    A holder that is inside its own HTTP deadline extends this wait, because that
    critical section is longer than the admission budget by design.
    """
    from app.ai.cancellation import PipelineCancellation

    started = time.perf_counter()
    wait_until = started + lock_wait_timeout_seconds
    extended = False
    while True:
        _reclaim_abandoned_holder(lock)
        updated, holder = _extend_wait_until(lock, wait_until)
        if updated > wait_until and not extended and holder is not None:
            extended = True
            logger.info(
                "ollama_inference_lock_waiting purpose=%s holder_purpose=%s "
                "holder_held_ms=%d wait_budget_ms=%d",
                purpose or "unspecified",
                holder.purpose,
                int((time.perf_counter() - holder.acquired_at) * 1000),
                int((updated - started) * 1000),
            )
        wait_until = updated
        if stop is not None and stop.is_set():
            logger.info("ollama_request_cancelled stage=lock_wait reason=consumer_closed")
            raise LLMCancelledError()
        if isinstance(cancel, PipelineCancellation) and cancel.is_cancelled():
            logger.info("ollama_request_cancelled stage=lock_wait")
            raise LLMCancelledError()
        from app.services.garment_analysis_queue import current_analysis_cancel

        analysis_cancel = current_analysis_cancel()
        if analysis_cancel is not None and analysis_cancel.is_set():
            logger.info("ollama_request_cancelled stage=lock_wait reason=garment_deleted")
            raise LLMCancelledError()
        remaining = wait_until - time.perf_counter()
        if remaining <= 0:
            _log_lock_timeout(lock, started=started, purpose=purpose)
            raise LLMLockTimeoutError()
        if lock.acquire(timeout=min(0.05, remaining)):
            try:
                if stop is not None and stop.is_set():
                    logger.info("ollama_request_cancelled stage=lock_wait reason=consumer_closed")
                    raise LLMCancelledError()
                if isinstance(cancel, PipelineCancellation) and cancel.is_cancelled():
                    logger.info("ollama_request_cancelled stage=lock_wait")
                    raise LLMCancelledError()
                analysis_cancel = current_analysis_cancel()
                if analysis_cancel is not None and analysis_cancel.is_set():
                    logger.info("ollama_request_cancelled stage=lock_wait reason=garment_deleted")
                    raise LLMCancelledError()
                if time.perf_counter() >= wait_until:
                    _log_lock_timeout(lock, started=started, purpose=purpose)
                    raise LLMLockTimeoutError()
            except BaseException:
                lock.release()
                raise
            _record_holder(lock, purpose=purpose, hold_seconds=hold_seconds)
            waited_ms = int((time.perf_counter() - started) * 1000)
            if waited_ms >= 50:
                logger.info(
                    "ollama_inference_lock_wait_ms=%d purpose=%s",
                    waited_ms,
                    purpose or "unspecified",
                )
            return waited_ms


async def _acquire_inference_lock_async(
    lock: threading.Lock,
    *,
    lock_wait_timeout_seconds: float,
    purpose: str,
    hold_seconds: float,
    cancel: object | None,
) -> int:
    """Async admission. Never blocks the event loop on the shared lock."""
    from app.ai.cancellation import PipelineCancellation

    started = time.perf_counter()
    wait_until = started + lock_wait_timeout_seconds
    extended = False
    while True:
        _reclaim_abandoned_holder(lock)
        updated, holder = _extend_wait_until(lock, wait_until)
        if updated > wait_until and not extended and holder is not None:
            extended = True
            logger.info(
                "ollama_inference_lock_waiting purpose=%s holder_purpose=%s "
                "holder_held_ms=%d wait_budget_ms=%d",
                purpose or "unspecified",
                holder.purpose,
                int((time.perf_counter() - holder.acquired_at) * 1000),
                int((updated - started) * 1000),
            )
        wait_until = updated
        if isinstance(cancel, PipelineCancellation) and cancel.is_cancelled():
            logger.info("ollama_request_cancelled stage=lock_wait")
            raise LLMCancelledError()
        from app.services.garment_analysis_queue import current_analysis_cancel

        analysis_cancel = current_analysis_cancel()
        if analysis_cancel is not None and analysis_cancel.is_set():
            logger.info("ollama_request_cancelled stage=lock_wait reason=garment_deleted")
            raise LLMCancelledError()
        remaining = wait_until - time.perf_counter()
        if remaining <= 0:
            _log_lock_timeout(lock, started=started, purpose=purpose)
            raise LLMLockTimeoutError()
        if lock.acquire(blocking=False):
            try:
                if isinstance(cancel, PipelineCancellation) and cancel.is_cancelled():
                    logger.info("ollama_request_cancelled stage=lock_wait")
                    raise LLMCancelledError()
                analysis_cancel = current_analysis_cancel()
                if analysis_cancel is not None and analysis_cancel.is_set():
                    logger.info("ollama_request_cancelled stage=lock_wait reason=garment_deleted")
                    raise LLMCancelledError()
                if time.perf_counter() >= wait_until:
                    _log_lock_timeout(lock, started=started, purpose=purpose)
                    raise LLMLockTimeoutError()
            except BaseException:
                lock.release()
                raise
            _record_holder(lock, purpose=purpose, hold_seconds=hold_seconds)
            return int((time.perf_counter() - started) * 1000)
        await asyncio.sleep(min(0.05, remaining))


@contextmanager
def ollama_inference(
    base_url: str,
    *,
    purpose: str,
    hold_seconds: float,
    lock_wait_timeout_seconds: float | None = None,
) -> Iterator[None]:
    """Serialize a non-gateway Ollama call on the same lock chat and vision use."""
    if lock_wait_timeout_seconds is None:
        from app.config.settings import settings

        lock_wait_timeout_seconds = settings.ollama_lock_wait_timeout_seconds
    lock = _shared_inference_lock(base_url.rstrip("/"))
    _acquire_inference_lock(
        lock,
        lock_wait_timeout_seconds=lock_wait_timeout_seconds,
        purpose=purpose,
        hold_seconds=hold_seconds,
        cancel=None,
    )
    try:
        yield
    finally:
        _release_inference_lock(lock)


def _translate_ollama_http_error(exc: httpx.HTTPError) -> NoReturn:
    """Map local connection failures separately from generation read timeouts."""
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        logger.warning("ollama_unreachable exception_type=%s", type(exc).__name__)
        raise LLMConnectionError() from exc
    if isinstance(exc, httpx.TimeoutException):
        raise LLMTimeoutError() from exc
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code if exc.response is not None else 502
        raise LLMResponseError(
            f"The language model provider returned HTTP {status}."
        ) from exc
    raise LLMConnectionError() from exc


class OllamaGateway:
    """Communicates with a local or remote Ollama instance."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: int,
        num_ctx: int = 8192,
        keep_alive: str = "10m",
        lock_wait_timeout_seconds: float = 30.0,
        client: httpx.Client | None = None,
        async_client: httpx.AsyncClient | None = None,
    ) -> None:
        if not math.isfinite(lock_wait_timeout_seconds) or not 0 < lock_wait_timeout_seconds <= 300:
            raise ValueError("Lock wait timeout must be finite and between 0 and 300 seconds.")
        self._lock_wait_timeout_seconds = float(lock_wait_timeout_seconds)
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._num_ctx = num_ctx
        self._keep_alive = keep_alive
        self._client = client or httpx.Client(timeout=ollama_http_timeout(timeout_seconds))
        self._async_client = async_client
        self._inference_lock = _shared_inference_lock(self._base_url)
        self.last_call: dict[str, Any] | None = None

    @staticmethod
    def _abort_stream_on_cancel(
        response: httpx.Response,
        cancel: object,
        finished: threading.Event,
    ) -> None:
        from app.ai.cancellation import PipelineCancellation

        if not isinstance(cancel, PipelineCancellation):
            return
        while not finished.is_set():
            if cancel.is_cancelled():
                try:
                    response.close()
                except Exception:
                    logger.info("ollama_stream_closed_after_cancel")
                return
            finished.wait(timeout=0.15)

    def _hold_budget(self, request: LLMCompletionRequest, *, honor_request_timeout: bool) -> float:
        """Match the HTTP read budget that will actually hold the lock."""
        if honor_request_timeout and request.timeout_seconds is not None:
            return float(request.timeout_seconds)
        return max(float(self._timeout_seconds), _MIN_READ_TIMEOUT_SECONDS)

    def _wait_for_inference_lock(
        self,
        cancel: object | None,
        *,
        purpose: str,
        hold_seconds: float,
        stop: threading.Event | None = None,
    ) -> int:
        """Own the lock only after cancellation/deadline checks succeed."""
        return _acquire_inference_lock(
            self._inference_lock,
            lock_wait_timeout_seconds=self._lock_wait_timeout_seconds,
            purpose=purpose,
            hold_seconds=hold_seconds,
            cancel=cancel,
            stop=stop,
        )

    async def _wait_for_inference_lock_async(
        self,
        cancel: object | None,
        *,
        purpose: str,
        hold_seconds: float,
    ) -> int:
        """Never leave a blocking acquisition running in an executor thread."""
        return await _acquire_inference_lock_async(
            self._inference_lock,
            lock_wait_timeout_seconds=self._lock_wait_timeout_seconds,
            purpose=purpose,
            hold_seconds=hold_seconds,
            cancel=cancel,
        )

    def complete(self, request: LLMCompletionRequest) -> str:
        """Send a chat completion request to Ollama."""
        from app.ai.cancellation import current_cancellation

        payload = self._build_chat_payload(request, stream=False)
        cancel = current_cancellation()
        started_at = time.perf_counter()
        queue_wait_ms = 0
        prompt_chars = sum(len(message.content) for message in request.messages)
        num_ctx = request.num_ctx or self._num_ctx

        try:
            queue_wait_ms = self._wait_for_inference_lock(
                cancel,
                purpose=request.purpose or "unspecified",
                hold_seconds=self._hold_budget(request, honor_request_timeout=cancel is None),
            )
            try:
                if cancel is not None and cancel.is_cancelled():
                    raise LLMCancelledError()
                if cancel is None:
                    timeout = None
                    if request.timeout_seconds is not None:
                        timeout = httpx.Timeout(
                            float(request.timeout_seconds),
                            connect=_CONNECT_TIMEOUT_SECONDS,
                        )
                    response = self._client.post(
                        f"{self._base_url}/api/chat",
                        json=payload,
                        timeout=timeout,
                    )
                    response.raise_for_status()
                    payload_json = response.json()
                else:
                    stream_payload = self._build_chat_payload(request, stream=True)
                    chunks: list[str] = []
                    last_frame: dict[str, Any] = {}
                    finished = threading.Event()
                    with self._client.stream(
                        "POST",
                        f"{self._base_url}/api/chat",
                        json=stream_payload,
                    ) as response:
                        response.raise_for_status()
                        watcher = threading.Thread(
                            target=self._abort_stream_on_cancel,
                            args=(response, cancel, finished),
                            daemon=True, name="ollama-cancel-watch",
                        )
                        watcher.start()
                        try:
                            for line in response.iter_lines():
                                if cancel.is_cancelled():
                                    response.close()
                                    logger.info(
                                        "ollama_request_cancelled purpose=%s elapsed_ms=%d stage=inference",
                                        request.purpose or "unspecified",
                                        int((time.perf_counter() - started_at) * 1000),
                                    )
                                    raise LLMCancelledError()
                                token, done, frame = self._parse_stream_frame(line)
                                if frame:
                                    last_frame = frame
                                if token:
                                    chunks.append(token)
                                if done:
                                    break
                        finally:
                            finished.set()
                            watcher.join(timeout=0.25)
                    if cancel.is_cancelled():
                        raise LLMCancelledError()
                    payload_json = {"message": {"content": "".join(chunks)}}
                    payload_json.update(
                        {
                            key: last_frame[key]
                            for key in (
                                "prompt_eval_count",
                                "prompt_eval_duration",
                                "eval_count",
                                "eval_duration",
                                "total_duration",
                                "load_duration",
                            )
                            if key in last_frame
                        }
                    )
                    if cancel is not None and cancel.is_cancelled():
                        raise LLMCancelledError()
            finally:
                _release_inference_lock(self._inference_lock)
        except LLMCancelledError:
            raise
        except httpx.HTTPError as exc:
            _translate_ollama_http_error(exc)

        content = self._extract_content(payload_json)
        timing = self._extract_timing(payload_json)
        wall_ms = int((time.perf_counter() - started_at) * 1000)
        self.last_call = {
            "model": self._model,
            "purpose": request.purpose or "unspecified",
            "num_ctx": num_ctx,
            "prompt_chars": prompt_chars,
            "prompt_eval_count": timing.get("prompt_eval_count"),
            "prompt_eval_ms": timing.get("prompt_eval_ms"),
            "eval_count": timing.get("eval_count"),
            "eval_ms": timing.get("eval_ms"),
            "load_ms": timing.get("load_ms"),
            "total_ms": timing.get("total_ms"),
            "queue_wait_ms": queue_wait_ms,
            "wall_clock_ms": wall_ms,
        }
        logger.info(
            "ollama_gateway_timing purpose=%s model=%s prompt_eval_ms=%s eval_ms=%s "
            "total_ms=%s load_ms=%s prompt_eval_count=%s eval_count=%s queue_wait_ms=%s wall_ms=%s",
            request.purpose or "unspecified",
            self._model,
            timing.get("prompt_eval_ms"),
            timing.get("eval_ms"),
            timing.get("total_ms"),
            timing.get("load_ms"),
            timing.get("prompt_eval_count"),
            timing.get("eval_count"),
            queue_wait_ms,
            wall_ms,
        )
        return content

    def stream(self, request: LLMCompletionRequest) -> Iterator[str]:
        """Yield assistant token deltas from Ollama's streaming chat API.

        Starlette resumes a sync SSE generator on arbitrary worker threads. httpx's
        sync client is not thread-safe, so the socket read stays on one thread and
        this generator only forwards queued tokens.
        """
        from app.ai.cancellation import current_cancellation

        payload = self._build_chat_payload(request, stream=True)
        cancel = current_cancellation()
        started_at = time.perf_counter()
        purpose = request.purpose or "unspecified"
        stop = threading.Event()
        response_box: list[httpx.Response] = []
        events: queue.Queue[object] = queue.Queue()

        def produce() -> None:
            acquired = False
            error: BaseException | None = None
            last_frame: dict[str, Any] = {}
            try:
                queue_wait_ms = self._wait_for_inference_lock(
                    cancel,
                    purpose=purpose,
                    hold_seconds=self._hold_budget(request, honor_request_timeout=False),
                    stop=stop,
                )
                acquired = True
                if stop.is_set() or (cancel is not None and cancel.is_cancelled()):
                    raise LLMCancelledError()
                finished = threading.Event()
                with self._client.stream(
                    "POST",
                    f"{self._base_url}/api/chat",
                    json=payload,
                ) as response:
                    response_box.append(response)
                    response.raise_for_status()
                    watcher = threading.Thread(
                        target=self._abort_stream_on_cancel,
                        args=(response, cancel, finished),
                        daemon=True,
                        name="ollama-cancel-watch",
                    )
                    watcher.start()
                    try:
                        for line in response.iter_lines():
                            if stop.is_set() or (cancel is not None and cancel.is_cancelled()):
                                response.close()
                                logger.info(
                                    "ollama_request_cancelled purpose=%s elapsed_ms=%d stage=inference",
                                    purpose,
                                    int((time.perf_counter() - started_at) * 1000),
                                )
                                raise LLMCancelledError()
                            token, done, frame = self._parse_stream_frame(line)
                            if frame:
                                last_frame = frame
                            if token:
                                events.put(token)
                            if done:
                                break
                    finally:
                        finished.set()
                        watcher.join(timeout=0.25)
                if stop.is_set() or (cancel is not None and cancel.is_cancelled()):
                    raise LLMCancelledError()
                if last_frame:
                    prompt_chars = sum(len(message.content) for message in request.messages)
                    num_ctx = request.num_ctx or self._num_ctx
                    timing = self._extract_timing(last_frame)
                    wall_ms = int((time.perf_counter() - started_at) * 1000)
                    self.last_call = {
                        "model": self._model,
                        "purpose": purpose,
                        "num_ctx": num_ctx,
                        "prompt_chars": prompt_chars,
                        "prompt_eval_count": timing.get("prompt_eval_count"),
                        "prompt_eval_ms": timing.get("prompt_eval_ms"),
                        "eval_count": timing.get("eval_count"),
                        "eval_ms": timing.get("eval_ms"),
                        "load_ms": timing.get("load_ms"),
                        "total_ms": timing.get("total_ms"),
                        "queue_wait_ms": queue_wait_ms,
                        "wall_clock_ms": wall_ms,
                    }
                    logger.info(
                        "ollama_gateway_timing purpose=%s model=%s prompt_eval_ms=%s eval_ms=%s "
                        "total_ms=%s load_ms=%s prompt_eval_count=%s eval_count=%s queue_wait_ms=%s wall_ms=%s",
                        purpose,
                        self._model,
                        timing.get("prompt_eval_ms"),
                        timing.get("eval_ms"),
                        timing.get("total_ms"),
                        timing.get("load_ms"),
                        timing.get("prompt_eval_count"),
                        timing.get("eval_count"),
                        queue_wait_ms,
                        wall_ms,
                    )
            except Exception as exc:
                if isinstance(exc, httpx.HTTPError):
                    try:
                        _translate_ollama_http_error(exc)
                    except Exception as translated:
                        error = translated
                else:
                    error = exc
            finally:
                if acquired:
                    _release_inference_lock(self._inference_lock)
                events.put(_STREAM_END if error is None else error)

        worker = threading.Thread(target=produce, name="ollama-stream", daemon=True)
        worker.start()
        try:
            while True:
                try:
                    item = events.get(timeout=0.1)
                except queue.Empty:
                    if not worker.is_alive():
                        raise LLMResponseError(
                            "Ollama stream ended before a result was produced."
                        ) from None
                    continue
                if item is _STREAM_END:
                    break
                if isinstance(item, BaseException):
                    raise item
                if isinstance(item, str):
                    yield item
        finally:
            stop.set()
            if response_box:
                try:
                    response_box[0].close()
                except Exception:
                    logger.info("ollama_stream_closed_after_cancel")
            worker.join(timeout=self._hold_budget(request, honor_request_timeout=False) + 1.0)

    async def stream_chat(self, request: LLMCompletionRequest) -> AsyncIterator[str]:
        """Stream asynchronously with bounded admission and owned cleanup."""
        from app.ai.cancellation import current_cancellation

        payload = self._build_chat_payload(request, stream=True)
        cancel = current_cancellation()
        await self._wait_for_inference_lock_async(
            cancel,
            purpose=request.purpose or "unspecified",
            hold_seconds=self._hold_budget(request, honor_request_timeout=False),
        )
        client = self._async_client
        owns_client = client is None
        try:
            if cancel is not None and cancel.is_cancelled():
                raise LLMCancelledError()
            if client is None:
                client = httpx.AsyncClient(timeout=ollama_http_timeout(self._timeout_seconds))
            async with client.stream("POST", f"{self._base_url}/api/chat", json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if cancel is not None and cancel.is_cancelled():
                        raise LLMCancelledError()
                    token, done, _frame = self._parse_stream_frame(line)
                    if token:
                        yield token
                    if done:
                        break
            if cancel is not None and cancel.is_cancelled():
                raise LLMCancelledError()
        except httpx.HTTPError as exc:
            _translate_ollama_http_error(exc)
        finally:
            _release_inference_lock(self._inference_lock)
            if owns_client and client is not None:
                await client.aclose()

    async def stream_completion(self, request: LLMCompletionRequest) -> AsyncIterator[str]:
        """Close the owned inner generator when an alias consumer stops."""
        async with aclosing(self.stream_chat(request)) as stream:
            async for token in stream:
                yield token

    def _build_chat_payload(
        self,
        request: LLMCompletionRequest,
        *,
        stream: bool,
    ) -> dict[str, object]:
        payload: dict[str, object] = {
            "model": self._model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in request.messages
            ],
            "stream": stream,
            "keep_alive": self._keep_alive,
            "options": {
                "temperature": request.temperature,
                "num_ctx": request.num_ctx or self._num_ctx,
            },
        }
        self._apply_response_format(payload, request)
        if request.max_output_tokens is not None:
            payload["options"]["num_predict"] = request.max_output_tokens
        if "qwen" in self._model.lower():
            payload["think"] = False
        return payload

    @staticmethod
    def _apply_response_format(payload: dict[str, object], request: LLMCompletionRequest) -> None:
        """Bare format=json makes llama3.2 emit generic demo JSON. Prefer an explicit schema."""
        if request.json_schema:
            payload["format"] = request.json_schema
        elif request.response_format == "json":
            payload["format"] = "json"
        roles = [message.role for message in request.messages]
        logger.info(
            "ollama_request purpose=%s roles=%s chars=%s num_ctx=%s format=%s",
            request.purpose or "unspecified",
            ",".join(roles),
            sum(len(message.content) for message in request.messages),
            payload.get("options", {}).get("num_ctx") if isinstance(payload.get("options"), dict) else None,
            "schema" if request.json_schema else request.response_format,
        )

    @staticmethod
    def _parse_stream_frame(line: str) -> tuple[str, bool, dict[str, Any] | None]:
        """Return (token, done, frame) parsed from one Ollama NDJSON stream line."""
        if not line:
            return "", False, None
        try:
            frame = json.loads(line)
        except json.JSONDecodeError:
            return "", False, None
        if not isinstance(frame, dict):
            return "", False, None
        message = frame.get("message")
        piece = ""
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            piece = message["content"]
        return piece, frame.get("done") is True, frame

    @staticmethod
    def _parse_stream_line(line: str) -> tuple[str, bool]:
        token, done, _frame = OllamaGateway._parse_stream_frame(line)
        return token, done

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
        if isinstance(content, str) and content.strip():
            return content.strip()
        raise LLMResponseError("Missing assistant content in Ollama response.")

    @classmethod
    def _extract_vision_content(cls, payload: dict[str, Any]) -> str:
        """Vision uses message.content only. Never persist or parse thinking."""
        return cls._extract_content(payload)

    def complete_with_image(
        self,
        request: LLMCompletionRequest,
        *,
        image_base64: str,
        model: str | None = None,
        keep_alive: str | None = None,
        timing: dict[str, object] | None = None,
    ) -> str:
        """Retain content-free diagnostics without changing completion behavior."""
        from app.ai.garment_analysis.vision_diagnostics import failure_diagnostics

        diagnostics: dict[str, object] = {}
        failure: BaseException | None = None
        started = time.perf_counter()
        try:
            return self._complete_with_image(
                request, image_base64=image_base64, model=model,
                keep_alive=keep_alive, timing=diagnostics,
            )
        except BaseException as exc:
            failure = exc
            if diagnostics.get("failure_category") in (None, "json_parsing_failure") and diagnostics.get("parse_failure_category") in ("empty_content", "unexpected_response_structure"):
                diagnostics["failure_category"] = diagnostics["parse_failure_category"]
            diagnostics.update(failure_diagnostics(exc, diagnostics))
            raise
        finally:
            diagnostics["request_duration_ms"] = round((time.perf_counter() - started) * 1000)
            self.last_vision_diagnostics = diagnostics.copy()
            if timing is not None:
                timing.update(diagnostics)
            # Exception-local evidence survives provider wrapping via __cause__.
            if failure is not None:
                failure.vision_diagnostics = diagnostics.copy()
            logger.info("ollama_vision_diagnostics %s", diagnostics)

    def _post_vision(self, payload: dict[str, object], cancel: object | None) -> httpx.Response:
        """POST a vision chat and close the client if the garment is deleted mid-call."""
        from app.ai.cancellation import PipelineCancellation
        from app.services.garment_analysis_queue import current_analysis_cancel

        analysis_cancel = current_analysis_cancel()
        if cancel is None and analysis_cancel is None:
            return self._client.post(f"{self._base_url}/api/chat", json=payload)

        finished = threading.Event()

        def watch() -> None:
            while not finished.is_set():
                deleted = analysis_cancel is not None and analysis_cancel.is_set()
                left = isinstance(cancel, PipelineCancellation) and cancel.is_cancelled()
                if deleted or left:
                    try:
                        self._client.close()
                    except Exception:
                        logger.info("ollama_vision_client_closed_after_cancel")
                    return
                finished.wait(0.05)

        watcher = threading.Thread(target=watch, daemon=True, name="ollama-vision-cancel")
        watcher.start()
        try:
            if self._vision_stop_requested(cancel, analysis_cancel):
                raise LLMCancelledError()
            return self._client.post(f"{self._base_url}/api/chat", json=payload)
        except LLMCancelledError:
            raise
        except Exception as exc:
            if self._vision_stop_requested(cancel, analysis_cancel):
                logger.info("ollama_vision_cancelled")
                raise LLMCancelledError() from exc
            raise
        finally:
            finished.set()
            watcher.join(timeout=0.1)

    @staticmethod
    def _vision_stop_requested(cancel: object | None, analysis_cancel: threading.Event | None) -> bool:
        from app.ai.cancellation import PipelineCancellation

        if analysis_cancel is not None and analysis_cancel.is_set():
            return True
        return isinstance(cancel, PipelineCancellation) and cancel.is_cancelled()

    def _complete_with_image(
        self,
        request: LLMCompletionRequest,
        *,
        image_base64: str,
        model: str | None = None,
        keep_alive: str | None = None,
        timing: dict[str, object] | None = None,
    ) -> str:
        """Send a chat completion request with a single base64-encoded image."""
        wall_started = time.perf_counter()
        queue_wait_ms = 0
        from app.ai.cancellation import current_cancellation

        cancel = current_cancellation()
        payload: dict[str, object] = {
            "model": model or self._model,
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
            # qwen3-vl otherwise spends a long thinking trace before the JSON.
            "think": False,
            "keep_alive": keep_alive or self._keep_alive,
            "options": {
                "temperature": request.temperature,
                "num_ctx": request.num_ctx or self._num_ctx,
            },
        }
        self._apply_response_format(payload, request)
        if request.max_output_tokens is not None:
            payload["options"]["num_predict"] = request.max_output_tokens

        try:
            if timing is not None:
                timing["stage"] = "inference_lock"
            queue_wait_ms = self._wait_for_inference_lock(
                cancel,
                purpose=request.purpose or "vision",
                hold_seconds=self._hold_budget(request, honor_request_timeout=False),
            )
            if timing is not None:
                timing["ollama_queue_wait_ms"] = queue_wait_ms
            try:
                if cancel is not None and cancel.is_cancelled():
                    raise LLMCancelledError()
                http_started = time.perf_counter()
                if timing is not None:
                    timing["stage"] = "http_request"
                try:
                    response = self._post_vision(payload, cancel)
                finally:
                    if timing is not None:
                        timing["http_duration_ms"] = round((time.perf_counter() - http_started) * 1000)
                if timing is not None:
                    status_code = response.status_code
                    timing["upstream_http_status"] = status_code if type(status_code) is int else None
                    timing["upstream_response_bytes"] = len(response.content) if isinstance(response.content, bytes) else None
                if timing is not None and type(status_code) is int and status_code >= 400:
                    from app.ai.garment_analysis.vision_diagnostics import safe_envelope_diagnostics
                    try:
                        timing.update(safe_envelope_diagnostics(response.json()))
                    except ValueError:
                        timing["upstream_error_body_json"] = False
                response.raise_for_status()
            finally:
                _release_inference_lock(self._inference_lock)
        except LLMCancelledError:
            raise
        except httpx.HTTPError as exc:
            logger.info("ollama_vision_failure category=transport_or_model_error exception_type=%s", type(exc).__name__)
            if timing is not None:
                timing["parse_failure_category"] = "transport_or_model_error"
                timing["ollama_wall_ms"] = int((time.perf_counter() - wall_started) * 1000)
            _translate_ollama_http_error(exc)

        if cancel is not None and cancel.is_cancelled():
            raise LLMCancelledError()
        if timing is not None:
            timing["stage"] = "response_envelope"
        try:
            body = response.json()
        except ValueError as exc:
            if timing is not None:
                timing["failure_category"] = "envelope_json_failure"
            logger.info("ollama_vision_failure category=unexpected_response_structure")
            if timing is not None:
                timing["parse_failure_category"] = "unexpected_response_structure"
            raise LLMResponseError("Invalid Ollama response envelope.") from exc
        if not isinstance(body, dict):
            logger.info("ollama_vision_failure category=unexpected_response_structure")
            if timing is not None:
                timing["parse_failure_category"] = "unexpected_response_structure"
            raise LLMResponseError("Unexpected Ollama response structure.")
        from app.ai.garment_analysis.vision_diagnostics import log_response, safe_envelope_diagnostics

        if timing is not None:
            timing.update(safe_envelope_diagnostics(body))

        message = body.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        status = {
            "ollama_done": body.get("done") if isinstance(body.get("done"), bool) else None,
            "ollama_done_reason": body.get("done_reason") if body.get("done_reason") in ("stop", "length", "load", "unload") else None,
        }
        diagnostics = log_response(content, status)
        if diagnostics["completion_incomplete"] or diagnostics["truncation_confirmed"]:
            diagnostics["failure_category"] = "incomplete_generation"
        elif diagnostics["parse_failure_category"]:
            diagnostics["failure_category"] = "json_parsing_failure"
        if timing is not None:
            timing.update(status)
            timing.update(diagnostics)
        logger.info("ollama_vision_completion done=%s reason=%s model_error=%s",
                    status["ollama_done"], status["ollama_done_reason"], bool(body.get("error")))

        extracted_timing = self._extract_timing(body)
        wall_ms = int((time.perf_counter() - wall_started) * 1000)
        if timing is not None:
            timing["ollama_wall_ms"] = wall_ms
            timing["ollama_queue_wait_ms"] = queue_wait_ms
            timing["ollama_load_ms"] = extracted_timing.get("load_ms")
            timing["ollama_prompt_eval_ms"] = extracted_timing.get("prompt_eval_ms")
            timing["ollama_eval_ms"] = extracted_timing.get("eval_ms")
            timing["ollama_total_ms"] = extracted_timing.get("total_ms")
            timing["ollama_prompt_eval_count"] = extracted_timing.get("prompt_eval_count")
            timing["ollama_eval_count"] = extracted_timing.get("eval_count")
        logger.info(
            "ollama_vision_timing model=%s wall_ms=%s load_ms=%s prompt_eval_ms=%s "
            "eval_ms=%s total_ms=%s prompt_eval_count=%s eval_count=%s queue_wait_ms=%s",
            model or self._model,
            wall_ms,
            extracted_timing.get("load_ms"),
            extracted_timing.get("prompt_eval_ms"),
            extracted_timing.get("eval_ms"),
            extracted_timing.get("total_ms"),
            extracted_timing.get("prompt_eval_count"),
            extracted_timing.get("eval_count"),
            queue_wait_ms,
        )
        if body.get("error"):
            if timing is not None:
                timing["parse_failure_category"] = "transport_or_model_error"
                timing["failure_category"] = "model_error"
            raise LLMResponseError("Ollama model error.")
        return self._extract_vision_content(body)


def warmup_ollama(
    *,
    base_url: str,
    model: str,
    keep_alive: str = "10m",
    timeout_seconds: float = 8.0,
) -> bool:
    """Load the configured model into memory with a tiny completion request."""
    url = f"{base_url.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "hi"}],
        "stream": False,
        "keep_alive": keep_alive,
        "options": {"num_predict": 1, "temperature": 0},
    }
    try:
        with ollama_inference(
            base_url,
            purpose="warmup",
            hold_seconds=float(ollama_http_timeout(timeout_seconds).read),
        ):
            with httpx.Client(timeout=ollama_http_timeout(timeout_seconds)) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
        logger.info("ollama_warmup_complete model=%s keep_alive=%s", model, keep_alive)
        return True
    except Exception as exc:
        logger.warning("ollama_warmup_failed model=%s error=%s", model, exc)
        return False


def build_ollama_gateway(
    *,
    base_url: str,
    model: str,
    timeout_seconds: int,
    num_ctx: int = 8192,
    keep_alive: str = "10m",
    lock_wait_timeout_seconds: float = 30.0,
) -> LLMGateway:
    """Create an Ollama gateway instance."""
    return OllamaGateway(
        base_url=base_url,
        model=model,
        timeout_seconds=timeout_seconds,
        num_ctx=num_ctx,
        keep_alive=keep_alive,
        lock_wait_timeout_seconds=lock_wait_timeout_seconds,
    )
