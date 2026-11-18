"""Small in-process queue for background garment analysis.

This is intentionally infrastructure-light for local development. Jobs are not
durable across backend restart, but item analysis_status is persisted so a
future durable worker can resume queued/analyzing work.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)


GarmentAnalysisJob = Callable[[int], None]


@dataclass(frozen=True)
class _QueuedJob:
    key: str
    enqueued_at: float
    run: GarmentAnalysisJob


class GarmentAnalysisQueue:
    """Sequential garment-analysis queue with duplicate in-flight protection."""

    def __init__(self, *, concurrency: int = 1, max_queue_size: int = 24) -> None:
        self._queue: queue.Queue[_QueuedJob] = queue.Queue(maxsize=max(1, max_queue_size))
        self._lock = threading.Lock()
        self._known: set[str] = set()
        self._started = False
        self._concurrency = max(1, concurrency)

    def enqueue(self, key: str, job: GarmentAnalysisJob) -> bool:
        """Queue a job once. Returns False when already queued/running."""
        with self._lock:
            if key in self._known:
                return False
            try:
                self._queue.put_nowait(
                    _QueuedJob(key=key, enqueued_at=time.perf_counter(), run=job)
                )
            except queue.Full:
                logger.warning(
                    "garment_analysis_queue_full key=%s queued=%d",
                    key,
                    self._queue.qsize(),
                )
                return False
            self._known.add(key)
            self._ensure_started_locked()
        logger.info("garment_analysis_job_queued key=%s", key)
        return True

    def is_known(self, key: str) -> bool:
        """Return True when a job is queued or currently running."""
        with self._lock:
            return key in self._known

    def _ensure_started_locked(self) -> None:
        if self._started:
            return
        self._started = True
        for index in range(self._concurrency):
            thread = threading.Thread(
                target=self._worker,
                name=f"garment-analysis-{index + 1}",
                daemon=True,
            )
            thread.start()

    def _worker(self) -> None:
        while True:
            job = self._queue.get()
            queue_wait_ms = int((time.perf_counter() - job.enqueued_at) * 1000)
            try:
                logger.info("garment_analysis_job_started key=%s queue_wait_ms=%d", job.key, queue_wait_ms)
                job.run(queue_wait_ms)
            except Exception as exc:
                logger.error("garment_analysis_job_crashed failure_type=%s", type(exc).__name__)
            finally:
                with self._lock:
                    self._known.discard(job.key)
                self._queue.task_done()


_QUEUE = GarmentAnalysisQueue(concurrency=1)


def get_garment_analysis_queue() -> GarmentAnalysisQueue:
    return _QUEUE
