"""End-to-end trace logging for outfit engine invocations."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from uuid import UUID

from app.ai.recommendation.outfit_engine_diagnostics import OutfitEngineDiagnostics
from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints

logger = logging.getLogger(__name__)


@dataclass
class CandidateTraceEntry:
    """One evaluated outfit candidate."""

    item_ids: tuple[UUID, ...]
    piece_names: tuple[str, ...]
    score: float | None
    accepted: bool
    rejection_rules: tuple[str, ...] = ()
    rationale_tags: tuple[str, ...] = ()
    score_breakdown: dict[str, float] = field(default_factory=dict)


@dataclass
class OutfitEngineTrace:
    """Full execution trace for a single outfit generation request."""

    database_item_count: int = 0
    engine_item_count: int = 0
    bucket_counts: dict[str, int] = field(default_factory=dict)
    constraint_state: dict[str, object] = field(default_factory=dict)
    candidates: list[CandidateTraceEntry] = field(default_factory=list)
    fallback_executed: bool = False
    fallback_returned_outfit: bool = False
    fallback_reason: str | None = None
    selected_item_ids: tuple[UUID, ...] = ()
    failure_reason: str | None = None
    response_reason_code: str | None = None

    def log_summary(self, *, user_message: str | None = None) -> None:
        """Emit a structured end-to-end trace for development debugging."""
        logger.info(
            "outfit_engine_trace_start message=%r database_items=%d engine_items=%d buckets=%s "
            "constraints=%s fallback_executed=%s fallback_returned=%s fallback_reason=%r",
            user_message,
            self.database_item_count,
            self.engine_item_count,
            self.bucket_counts,
            self.constraint_state,
            self.fallback_executed,
            self.fallback_returned_outfit,
            self.fallback_reason,
        )
        for index, candidate in enumerate(self.candidates[:40], start=1):
            logger.info(
                "outfit_engine_trace_candidate #%d pieces=%s score=%s accepted=%s rules=%s tags=%s breakdown=%s ids=%s",
                index,
                " + ".join(candidate.piece_names) or "(unnamed)",
                candidate.score,
                candidate.accepted,
                ", ".join(candidate.rejection_rules) or "-",
                ", ".join(candidate.rationale_tags) or "-",
                candidate.score_breakdown,
                [str(item_id) for item_id in candidate.item_ids],
            )
        if len(self.candidates) > 40:
            logger.info(
                "outfit_engine_trace_candidate_overflow count=%d",
                len(self.candidates) - 40,
            )
        logger.info(
            "outfit_engine_trace_result selected_ids=%s failure_reason=%r response_reason=%r",
            [str(item_id) for item_id in self.selected_item_ids],
            self.failure_reason,
            self.response_reason_code,
        )


def constraints_to_trace_payload(constraints: UserOutfitConstraints) -> dict[str, object]:
    """Serialize active constraints for trace logs."""
    return {
        "require_complete_outfit": constraints.require_complete_outfit,
        "requested_colors": list(constraints.requested_colors),
        "excluded_colors": list(constraints.excluded_colors),
        "excluded_categories": list(constraints.excluded_categories),
        "required_item_ids": [str(item_id) for item_id in constraints.required_item_ids],
        "no_heels": constraints.no_heels,
        "only_dresses": constraints.only_dresses,
        "surprise_mode": constraints.surprise_mode,
        "locked_item_ids": [str(item_id) for item_id in constraints.locked_item_ids],
        "temperature_intent": constraints.temperature_intent,
        "weather_intent": constraints.weather_intent,
    }


def trace_from_diagnostics(
    diagnostics: OutfitEngineDiagnostics,
    *,
    constraints: UserOutfitConstraints,
    candidate_traces: list[CandidateTraceEntry] | None = None,
) -> OutfitEngineTrace:
    """Build a trace object from engine diagnostics."""
    return OutfitEngineTrace(
        database_item_count=diagnostics.database_item_count,
        engine_item_count=diagnostics.engine_item_count,
        bucket_counts=dict(diagnostics.bucket_counts),
        constraint_state=constraints_to_trace_payload(constraints),
        candidates=list(candidate_traces or []),
        fallback_executed=diagnostics.fallback_used,
        fallback_returned_outfit=bool(diagnostics.selected_candidate_ids),
        fallback_reason=(
            ", ".join(diagnostics.compromise_reasons)
            if diagnostics.compromise_reasons
            else None
        ),
        selected_item_ids=diagnostics.selected_candidate_ids,
        failure_reason=diagnostics.failure_reason or diagnostics.primary_failure_reason(),
    )
