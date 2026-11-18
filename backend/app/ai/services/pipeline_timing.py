"""Per-stage latency instrumentation for Adèle's message pipeline."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

logger = logging.getLogger(__name__)


@dataclass
class PipelineTimingTracker:
    """Record elapsed time between pipeline stages for one message request."""

    conversation_id: UUID
    _started_at: float = field(default_factory=time.perf_counter)
    _last_mark_at: float = field(default_factory=time.perf_counter)
    _stages: list[tuple[str, int, int]] = field(default_factory=list)

    def mark(self, stage: str) -> None:
        """Record a named pipeline stage."""
        now = time.perf_counter()
        elapsed_ms = int((now - self._started_at) * 1000)
        delta_ms = int((now - self._last_mark_at) * 1000)
        self._stages.append((stage, elapsed_ms, delta_ms))
        self._last_mark_at = now

    @property
    def total_ms(self) -> int:
        """Return total elapsed milliseconds since tracking started."""
        return int((time.perf_counter() - self._started_at) * 1000)

    def stage_summary(self) -> dict[str, int]:
        """Return cumulative milliseconds keyed by stage name."""
        return {name: elapsed for name, elapsed, _ in self._stages}

    def log_summary(self, *, event: str = "adelle_pipeline_timing", **extra: Any) -> None:
        """Emit structured timing logs for the completed pipeline."""
        total_ms = self.total_ms
        payload: dict[str, Any] = {
            "conversation_id": str(self.conversation_id),
            "total_ms": total_ms,
            **extra,
        }
        for index, (stage, elapsed_ms, delta_ms) in enumerate(self._stages):
            payload[f"stage_{index + 1}"] = stage
            payload[f"stage_{index + 1}_elapsed_ms"] = elapsed_ms
            payload[f"stage_{index + 1}_delta_ms"] = delta_ms
        logger.info(event, extra=payload)
