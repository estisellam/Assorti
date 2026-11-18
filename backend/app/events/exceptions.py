"""Concurrency and event-sourcing errors."""

from __future__ import annotations

from app.core.exceptions import AppError


class ConcurrencyConflictError(AppError):
    """Raised when appending events with a stale aggregate version."""

    def __init__(self, *, expected_version: int, actual_version: int) -> None:
        super().__init__(
            code="CONCURRENCY_CONFLICT",
            message=(
                "The aggregate was modified by another request. "
                f"Expected version {expected_version}, found {actual_version}."
            ),
            status_code=409,
            details={
                "expected_version": expected_version,
                "actual_version": actual_version,
            },
        )


class AggregateNotFoundError(AppError):
    """Raised when an event-sourced aggregate stream is empty or deleted."""

    def __init__(self, aggregate_type: str) -> None:
        super().__init__(
            code="AGGREGATE_NOT_FOUND",
            message=f"The {aggregate_type} aggregate was not found in the event store.",
            status_code=404,
        )
