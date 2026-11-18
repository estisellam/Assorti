"""Structured diagnostics for deterministic outfit engine decisions."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from uuid import UUID

logger = logging.getLogger(__name__)


@dataclass
class GarmentRejection:
    """Why a garment did not appear in scored outfit candidates."""

    item_id: UUID
    item_name: str
    category: str
    reason: str


@dataclass
class CandidateRejectionSample:
    """Detailed record of one rejected outfit combination."""

    piece_names: tuple[str, ...]
    reasons: tuple[str, ...]


@dataclass
class OutfitEngineDiagnostics:
    """Audit trail for a single outfit engine invocation."""

    database_item_count: int = 0
    engine_item_count: int = 0
    bucket_counts: dict[str, int] = field(default_factory=dict)
    candidates_evaluated: int = 0
    candidates_accepted: int = 0
    candidate_rejections: dict[str, int] = field(default_factory=dict)
    candidate_rejection_samples: list[CandidateRejectionSample] = field(default_factory=list)
    garment_rejections: list[GarmentRejection] = field(default_factory=list)
    failure_reason: str | None = None
    fallback_used: bool = False
    compromise_reasons: tuple[str, ...] = ()
    selected_candidate_ids: tuple[UUID, ...] = ()
    selected_candidate_score: float | None = None
    color_strategy: str | None = None
    color_strategy_reason: str | None = None

    def record_candidate_rejection(
        self,
        reasons: tuple[str, ...],
        *,
        piece_names: tuple[str, ...] = (),
    ) -> None:
        """Track why a candidate combination was rejected."""
        self.candidates_evaluated += 1
        for reason in reasons:
            self.candidate_rejections[reason] = self.candidate_rejections.get(reason, 0) + 1
        if piece_names:
            self.candidate_rejection_samples.append(
                CandidateRejectionSample(piece_names=piece_names, reasons=reasons)
            )
            logger.debug(
                "outfit_candidate_rejected pieces=%s rules=%s",
                " + ".join(piece_names),
                ", ".join(reasons),
            )

    def record_candidate_accepted(self) -> None:
        """Track an accepted candidate combination."""
        self.candidates_evaluated += 1
        self.candidates_accepted += 1

    def log_summary(self) -> None:
        """Emit a structured summary for operational debugging."""
        logger.info(
            "outfit_engine_diagnostics database_items=%d engine_items=%d buckets=%s "
            "evaluated=%d accepted=%d candidate_rejections=%s failure_reason=%r "
            "fallback_used=%s compromise_reasons=%s",
            self.database_item_count,
            self.engine_item_count,
            self.bucket_counts,
            self.candidates_evaluated,
            self.candidates_accepted,
            self.candidate_rejections,
            self.failure_reason,
            self.fallback_used,
            self.compromise_reasons,
        )
        for rejection in self.garment_rejections[:20]:
            logger.info(
                "outfit_engine_garment_rejection item=%s category=%s reason=%s",
                rejection.item_name,
                rejection.category,
                rejection.reason,
            )
        for sample in self.candidate_rejection_samples[:20]:
            logger.info(
                "outfit_engine_candidate_rejection pieces=%s rules=%s",
                " + ".join(sample.piece_names),
                ", ".join(sample.reasons),
            )

    def primary_failure_reason(self, *, require_footwear: bool = False) -> str:
        """Return the most actionable deterministic failure reason."""
        if self.failure_reason:
            return self.failure_reason
        if self.engine_item_count == 0:
            return "no_items_loaded"
        if self.bucket_counts.get("dress", 0) == 0 and (
            self.bucket_counts.get("top", 0) == 0 or self.bucket_counts.get("bottom", 0) == 0
        ):
            if self.bucket_counts.get("top", 0) == 0:
                return "no_compatible_tops"
            if self.bucket_counts.get("bottom", 0) == 0:
                return "no_compatible_bottoms"
            return "missing_core_garments"
        if self.bucket_counts.get("shoe", 0) == 0:
            has_core = (
                self.bucket_counts.get("dress", 0) > 0
                or (
                    self.bucket_counts.get("top", 0) > 0
                    and self.bucket_counts.get("bottom", 0) > 0
                )
            )
            if has_core and require_footwear:
                return "missing_footwear"
            if self.bucket_counts.get("dress", 0) == 0:
                return "no_compatible_shoes"
        if self.candidates_accepted == 0 and self.candidate_rejections:
            return max(self.candidate_rejections.items(), key=lambda entry: entry[1])[0]
        return "no_valid_combination"

    def to_payload(self) -> dict[str, object]:
        """Serialize diagnostics for developer-mode clients."""
        return {
            "database_item_count": self.database_item_count,
            "engine_item_count": self.engine_item_count,
            "bucket_counts": dict(self.bucket_counts),
            "candidates_evaluated": self.candidates_evaluated,
            "candidates_accepted": self.candidates_accepted,
            "candidate_rejections": dict(self.candidate_rejections),
            "candidate_rejection_samples": [
                {
                    "piece_names": list(sample.piece_names),
                    "reasons": list(sample.reasons),
                }
                for sample in self.candidate_rejection_samples[:20]
            ],
            "garment_rejections": [
                {
                    "item_id": str(rejection.item_id),
                    "item_name": rejection.item_name,
                    "category": rejection.category,
                    "reason": rejection.reason,
                }
                for rejection in self.garment_rejections[:20]
            ],
            "failure_reason": self.failure_reason,
            "fallback_used": self.fallback_used,
            "compromise_reasons": list(self.compromise_reasons),
            "selected_candidate_ids": [str(item_id) for item_id in self.selected_candidate_ids],
            "selected_candidate_score": self.selected_candidate_score,
            "color_strategy": self.color_strategy,
            "color_strategy_reason": self.color_strategy_reason,
        }
