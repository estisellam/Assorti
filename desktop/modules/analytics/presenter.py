"""Analytics desktop presenter."""

from __future__ import annotations

import logging
from typing import Any

from core.api_client import ApiClientError
from core.api_errors import should_surface_api_error
from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot
from shiboken6 import isValid

from modules.analytics.model import AnalyticsModel
from modules.analytics.view import AnalyticsView
from shared.base import BasePresenter

logger = logging.getLogger(__name__)


class _AnalyticsWorker(QObject):
    """Background worker for analytics data loading."""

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
                self.failed.emit(str(exc))
        else:
            self.finished.emit(result)


class _AnalyticsTaskFinisher(QObject):
    """Deliver analytics worker results on the GUI thread."""

    def __init__(
        self,
        *,
        presenter: AnalyticsPresenter,
        worker: _AnalyticsWorker,
        thread: QThread,
        on_success,
        task_name: str,
        parent: QObject,
    ) -> None:
        super().__init__(parent)
        self._presenter = presenter
        self._worker = worker
        self._thread = thread
        self._on_success = on_success
        self._task_name = task_name

    @Slot(object)
    def handle_success(self, payload: object) -> None:
        if not self._presenter._view_is_alive():
            return
        logger.info("Analytics task completed: %s", self._task_name)
        self._on_success(payload)

    @Slot(str)
    def handle_failure(self, message: str) -> None:
        if not self._presenter._view_is_alive():
            return
        logger.warning("Analytics task failed: %s (%s)", self._task_name, message)
        self._presenter.view.show_error(message)

    @Slot()
    def quit_thread(self) -> None:
        if self._thread.isRunning():
            self._thread.quit()

    @Slot()
    def release_task(self) -> None:
        self._presenter._release_worker(self._worker, self._thread)


class AnalyticsPresenter(BasePresenter[AnalyticsView, AnalyticsModel]):
    """Load wardrobe analytics and render chart snapshots."""

    def __init__(self, view: AnalyticsView, model: AnalyticsModel) -> None:
        super().__init__(view, model)
        self._clothing_items: list[dict[str, Any]] = []
        self._outfits: list[dict[str, Any]] = []
        self._analytics_payload: dict[str, Any] | None = None
        self._load_generation = 0
        self._workers: list[_AnalyticsWorker] = []
        self._threads: list[QThread] = []
        self.load()

    def load(self) -> None:
        """Load analytics data asynchronously."""
        self._load_generation += 1
        generation = self._load_generation
        self.view.clear_error()
        self.view.set_loading(True)

        self._run_section(
            task_name="clothing_items",
            operation=self.model.load_clothing_items,
            on_success=lambda payload, gen=generation: self._apply_clothing_items(payload, gen),
        )
        self._run_section(
            task_name="outfits",
            operation=self.model.load_outfits,
            on_success=lambda payload, gen=generation: self._apply_outfits(payload, gen),
        )
        self._run_section(
            task_name="wardrobe_analytics",
            operation=self.model.load_wardrobe_analytics,
            on_success=lambda payload, gen=generation: self._apply_analytics(payload, gen),
        )

    def _apply_clothing_items(self, clothing_items: list[dict[str, Any]], generation: int) -> None:
        if generation != self._load_generation:
            return
        self._clothing_items = clothing_items
        self._refresh_snapshot(generation)

    def _apply_outfits(self, outfits: list[dict[str, Any]], generation: int) -> None:
        if generation != self._load_generation:
            return
        self._outfits = outfits
        self._refresh_snapshot(generation)

    def _apply_analytics(self, payload: dict[str, Any], generation: int) -> None:
        if generation != self._load_generation:
            return
        self._analytics_payload = payload
        self._refresh_snapshot(generation)

    def _refresh_snapshot(self, generation: int) -> None:
        if generation != self._load_generation:
            return
        snapshot = self.model.build_analytics_snapshot(
            clothing_items=self._clothing_items,
            outfits=self._outfits,
            analytics_payload=self._analytics_payload,
        )
        self.view.set_analytics_snapshot(snapshot)
        self.view.set_loading(False)

    def _run_section(self, *, task_name: str, operation, on_success) -> None:
        if not self._view_is_alive():
            return

        worker = _AnalyticsWorker(operation)
        thread = QThread()
        worker.moveToThread(thread)
        self._workers.append(worker)
        self._threads.append(thread)

        finisher = _AnalyticsTaskFinisher(
            presenter=self,
            worker=worker,
            thread=thread,
            on_success=on_success,
            task_name=task_name,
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

    def _release_worker(self, worker: _AnalyticsWorker, thread: QThread) -> None:
        if worker in self._workers:
            self._workers.remove(worker)
        if thread in self._threads:
            self._threads.remove(thread)
        worker.deleteLater()
        thread.deleteLater()

    def _view_is_alive(self) -> bool:
        return isValid(self.view)
