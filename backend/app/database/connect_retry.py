"""Retry transient database connect failures (Docker Postgres startup, Azure pause)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Failures that usually succeed after a short wait (Postgres starting, Azure pause).
_TRANSIENT_MARKERS = (
    "the database system is starting up",
    "connection refused",
    "could not connect to server",
    "server closed the connection unexpectedly",
    "40613",  # Azure SQL: database is not currently available (paused / starting)
    "40197",
    "40501",
    "40549",
    "49918",
    "49919",
    "49920",
    "10928",
    "10929",
    "not currently available",
)


def is_transient_database_error(exc: BaseException) -> bool:
    """Return True when the failure is likely to succeed after a retry."""
    message = str(exc).lower()
    return any(marker.lower() in message for marker in _TRANSIENT_MARKERS)


def connect_with_retry(
    connect: Callable[..., T],
    args: tuple[Any, ...] = (),
    kwargs: dict[str, Any] | None = None,
    *,
    attempts: int,
    delay_seconds: float,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Call ``connect`` and retry transient database startup failures."""
    connect_kwargs = kwargs or {}
    last_error: BaseException | None = None
    total_attempts = max(1, attempts)
    for attempt in range(1, total_attempts + 1):
        try:
            return connect(*args, **connect_kwargs)
        except Exception as exc:
            last_error = exc
            if not is_transient_database_error(exc) or attempt >= total_attempts:
                raise
            logger.warning(
                "Database is not ready (attempt %s/%s); retrying in %.1fs: %s",
                attempt,
                total_attempts,
                delay_seconds,
                exc,
            )
            sleep(delay_seconds)
    assert last_error is not None
    raise last_error
