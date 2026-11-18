"""Background workers for Adèle stylist API and SSE streaming.

Workers run on dedicated QThreads and must never touch QWidget instances.
They emit primitive payloads only; the presenter/view update UI on the main thread.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from typing import Any

from core.api_client import ApiClientError
from core.api_errors import should_surface_api_error
from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot

logger = logging.getLogger(__name__)


class TaskWorker(QObject):
    """Background worker for stylist API calls."""

    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, operation: Callable[[], object]) -> None:
        super().__init__()
        self._operation = operation

    @Slot()
    def run(self) -> None:
        logger.info("TaskWorker.run entered")
        try:
            logger.info("TaskWorker callable invocation started")
            result = self._operation()
            logger.info("TaskWorker callable invocation completed")
        except (ApiClientError, RuntimeError) as exc:
            logger.warning("TaskWorker error: %s", exc, exc_info=True)
            if should_surface_api_error(exc):
                self.failed.emit(str(exc))
            else:
                self.failed.emit("")
        except Exception:
            logger.exception("Unexpected stylist TaskWorker error")
            self.failed.emit("Something went wrong. Please try again.")
        else:
            logger.info("TaskWorker emitting finished")
            self.finished.emit(result)


class StreamTaskWorker(QObject):
    """Background worker that consumes SSE events and emits caption tokens."""

    finished = Signal(object)
    failed = Signal(str)
    token = Signal(str)

    def __init__(
        self,
        stream_operation: Callable[[], Iterator[dict[str, Any]]],
        fallback_operation: Callable[[], object],
    ) -> None:
        super().__init__()
        self._stream_operation = stream_operation
        self._fallback_operation = fallback_operation

    @Slot()
    def run(self) -> None:
        logger.info("StreamTaskWorker.run entered")
        try:
            done_payload: object | None = None
            received_event = False
            try:
                for event in self._stream_operation():
                    received_event = True
                    kind = str(event.get("kind") or "")
                    data = event.get("data")
                    if kind == "token":
                        text = ""
                        if isinstance(data, dict):
                            text = str(data.get("text") or "")
                        if text:
                            self.token.emit(text)
                    elif kind == "done":
                        if isinstance(data, dict):
                            done_payload = data
                    elif kind == "error":
                        message = "Adèle could not complete this reply."
                        if isinstance(data, dict) and data.get("message"):
                            message = str(data["message"])
                        raise ApiClientError(message)
            except ApiClientError as exc:
                if received_event:
                    raise
                logger.info(
                    "SSE stream unavailable; falling back to send_message: %s",
                    exc,
                )
                done_payload = self._fallback_operation()
            if done_payload is None:
                if received_event:
                    raise ApiClientError("The stylist stream ended without a reply.")
                done_payload = self._fallback_operation()
        except (ApiClientError, RuntimeError) as exc:
            logger.warning("StreamTaskWorker error: %s", exc, exc_info=True)
            if should_surface_api_error(exc):
                self.failed.emit(str(exc))
            else:
                self.failed.emit("")
            return
        except Exception:
            logger.exception("Unexpected stylist StreamTaskWorker error")
            self.failed.emit("Something went wrong. Please try again.")
            return
        logger.info("StreamTaskWorker emitting finished")
        self.finished.emit(done_payload)


class TaskFinisher(QObject):
    """Deliver worker results on the GUI thread via queued slot invocations."""

    def __init__(
        self,
        *,
        worker: TaskWorker | StreamTaskWorker,
        thread: QThread,
        on_success: Callable[[object], None],
        on_failure: Callable[[str], None],
        clear_flags: Callable[[], None],
        task_name: str,
        on_token: Callable[[str], None] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._worker = worker
        self._thread = thread
        self._on_success = on_success
        self._on_failure = on_failure
        self._clear_flags = clear_flags
        self._on_token = on_token
        self._task_name = task_name

    @Slot(object)
    def handle_success(self, result: object) -> None:
        logger.info("TaskFinisher success task=%s", self._task_name)
        self._on_success(result)

    @Slot(str)
    def handle_failure(self, message: str) -> None:
        logger.info(
            "TaskFinisher failure task=%s message=%r",
            self._task_name,
            message,
        )
        self._on_failure(message)

    @Slot(str)
    def handle_token(self, text: str) -> None:
        if self._on_token is not None and text:
            self._on_token(text)

    @Slot()
    def handle_clear_flags(self) -> None:
        self._clear_flags()

    @Slot()
    def quit_thread(self) -> None:
        if self._thread.isRunning():
            self._thread.quit()

    @Slot()
    def release_task(self) -> None:
        logger.info("TaskFinisher release task=%s", self._task_name)
        self._worker.deleteLater()
        self._thread.deleteLater()
        self.deleteLater()


def connect_worker_lifecycle(
    *,
    thread: QThread,
    worker: TaskWorker | StreamTaskWorker,
    finisher: TaskFinisher,
) -> None:
    """Wire worker signals to main-thread finisher slots."""
    queued = Qt.ConnectionType.QueuedConnection
    thread.started.connect(worker.run, queued)
    worker.finished.connect(finisher.handle_success, queued)
    worker.failed.connect(finisher.handle_failure, queued)
    worker.finished.connect(finisher.handle_clear_flags, queued)
    worker.failed.connect(finisher.handle_clear_flags, queued)
    worker.finished.connect(finisher.quit_thread, queued)
    worker.failed.connect(finisher.quit_thread, queued)
    thread.finished.connect(finisher.release_task, queued)
    if isinstance(worker, StreamTaskWorker):
        worker.token.connect(finisher.handle_token, queued)
