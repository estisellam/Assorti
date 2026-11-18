"""Calendar desktop presenter."""

from __future__ import annotations

import logging
from typing import Any

from core.api_client import ApiClientError
from core.api_errors import should_surface_api_error, user_facing_api_error_message
from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot
from shiboken6 import isValid

from modules.calendar.model import CalendarModel
from modules.calendar.view import CalendarView
from shared.base import BasePresenter

logger = logging.getLogger(__name__)

_LOAD_FAILURE_MESSAGE = (
    "We couldn't load your calendar just now. Please try again in a moment."
)
_CREATE_FAILURE_MESSAGE = (
    "We couldn't save that event just now. Please try again in a moment."
)


class _CalendarWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, operation) -> None:
        super().__init__()
        self._operation = operation

    def run(self) -> None:
        try:
            result = self._operation()
        except (ApiClientError, RuntimeError) as exc:
            if should_surface_api_error(exc):
                self.failed.emit(user_facing_api_error_message(exc) or _LOAD_FAILURE_MESSAGE)
            else:
                self.failed.emit(_LOAD_FAILURE_MESSAGE)
        else:
            self.finished.emit(result)


class _CalendarTaskFinisher(QObject):
    """Deliver calendar worker results on the GUI thread."""

    def __init__(
        self,
        *,
        presenter: CalendarPresenter,
        worker: _CalendarWorker,
        thread: QThread,
        on_success,
        on_failure,
        parent: QObject,
    ) -> None:
        super().__init__(parent)
        self._presenter = presenter
        self._worker = worker
        self._thread = thread
        self._on_success = on_success
        self._on_failure = on_failure

    @Slot(object)
    def handle_success(self, payload: object) -> None:
        if not self._presenter._view_is_alive():
            return
        self._on_success(payload)

    @Slot(str)
    def handle_failure(self, message: str) -> None:
        if not self._presenter._view_is_alive():
            return
        self._on_failure(message)

    @Slot()
    def quit_thread(self) -> None:
        if self._thread.isRunning():
            self._thread.quit()

    @Slot()
    def release_task(self) -> None:
        presenter = self._presenter
        worker = self._worker
        thread = self._thread
        if worker in presenter._workers:
            presenter._workers.remove(worker)
        if thread in presenter._threads:
            presenter._threads.remove(thread)
        worker.deleteLater()
        thread.deleteLater()
        self.deleteLater()


class CalendarPresenter(BasePresenter[CalendarView, CalendarModel]):
    """Load and manage calendar events asynchronously."""

    def __init__(self, view: CalendarView, model: CalendarModel) -> None:
        super().__init__(view, model)
        self._workers: list[_CalendarWorker] = []
        self._threads: list[QThread] = []
        self._events: list[dict[str, Any]] = []
        self._outfits: list[dict[str, Any]] = []

        self.view.create_event_requested.connect(self._handle_create_requested)
        self.load()

    def load(self) -> None:
        if not self._view_is_alive():
            return
        self.view.set_loading(True)
        self.view.clear_error()
        self._run_task(
            operation=self._load_events_and_outfits,
            on_success=self._handle_events_loaded,
            on_failure=self._handle_load_failed,
        )

    def link_outfit_to_event(self, event_id: str, outfit_id: str) -> None:
        """Attach a saved outfit to a calendar event."""
        if not event_id or not outfit_id:
            return
        self.view.set_loading(True)
        self._run_task(
            operation=lambda: self.model.update_event(
                event_id,
                {"outfit_id": outfit_id},
            ),
            on_success=lambda _payload: self.load(),
            on_failure=self._handle_mutation_failed,
        )

    def _load_events_and_outfits(self) -> list[dict[str, Any]]:
        self._outfits = self.model.list_outfits()
        return self.model.load_upcoming_events()

    def _handle_create_requested(self) -> None:
        if not self._view_is_alive():
            return
        payload = self.view.open_create_event_dialog(self._outfits)
        if payload is None:
            return
        self.view.set_loading(True)
        self.view.clear_error()
        self._run_task(
            operation=lambda: self.model.create_event(payload),
            on_success=lambda _created: self.load(),
            on_failure=self._handle_create_failed,
        )

    def _handle_events_loaded(self, events: object) -> None:
        if not self._view_is_alive():
            return
        self._events = list(events) if isinstance(events, list) else []
        self.view.set_loading(False)
        self.view.set_events(self._events)

    def _handle_load_failed(self, message: str) -> None:
        if not self._view_is_alive():
            return
        logger.warning("Calendar load failed: %s", message)
        self.view.set_loading(False)
        self.view.set_events([])
        self.view.show_error(message or _LOAD_FAILURE_MESSAGE)

    def _handle_create_failed(self, message: str) -> None:
        if not self._view_is_alive():
            return
        logger.warning("Calendar create failed: %s", message)
        self.view.set_loading(False)
        self.view.show_error(message or _CREATE_FAILURE_MESSAGE)

    def _handle_mutation_failed(self, message: str) -> None:
        if not self._view_is_alive():
            return
        logger.warning("Calendar update failed: %s", message)
        self.view.set_loading(False)
        self.view.show_error(message or _CREATE_FAILURE_MESSAGE)

    def _run_task(self, *, operation, on_success, on_failure) -> None:
        if not self._view_is_alive():
            return

        worker = _CalendarWorker(operation)
        thread = QThread()
        worker.moveToThread(thread)
        self._workers.append(worker)
        self._threads.append(thread)

        finisher = _CalendarTaskFinisher(
            presenter=self,
            worker=worker,
            thread=thread,
            on_success=on_success,
            on_failure=on_failure,
            parent=self.view,
        )

        queued = Qt.ConnectionType.QueuedConnection
        thread.started.connect(worker.run, queued)
        worker.finished.connect(finisher.handle_success, queued)
        worker.failed.connect(finisher.handle_failure, queued)
        worker.finished.connect(finisher.quit_thread, queued)
        worker.failed.connect(finisher.quit_thread, queued)
        thread.finished.connect(finisher.release_task, queued)
        thread.start()

    def _view_is_alive(self) -> bool:
        return isValid(self.view)
