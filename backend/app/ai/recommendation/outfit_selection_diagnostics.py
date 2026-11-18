"""Structured diagnostics for the outfit selection pipeline."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from uuid import UUID

from app.ai.fashion_intelligence.ranking import OutfitQualityRanker
from app.ai.fashion_intelligence.schemas import FashionEvaluationReport
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.outfit_engine_diagnostics import OutfitEngineDiagnostics
from app.ai.services.outfit_recommendation_validator import (
    OutfitRecommendationFailureReason,
    OutfitRecommendationValidation,
)
from app.ai.wardrobe_index.schemas import WardrobeIndex

logger = logging.getLogger(__name__)


@dataclass
class CandidateDiagnostic:
    """Diagnostics for one outfit candidate."""

    candidate_index: int
    item_ids: tuple[str, ...]
    item_names: tuple[str, ...]
    engine_score: float
    intelligence_score: float | None = None
    quality_score: float | None = None
    selected: bool = False
    rejection_reason: str | None = None


@dataclass
class OutfitSelectionDiagnostics:
    """End-to-end outfit selection trace for debugging."""

    engine_candidate_count: int = 0
    evaluated_candidate_count: int = 0
    evaluation_report_count: int = 0
    valid_report_count: int = 0
    invalid_report_count: int = 0
    selected_candidate_index: int | None = None
    winning_quality_score: float | None = None
    winning_intelligence_score: float | None = None
    winning_engine_score: float | None = None
    locked_item_count: int = 0
    renderable_item_count: int = 0
    wardrobe_index_item_count: int = 0
    wardrobe_index_bucket_counts: dict[str, int] = field(default_factory=dict)
    wardrobe_context_item_count: int = 0
    validation_state: str = "NOT_RUN"
    validation_passed: bool = False
    validation_reason: str | None = None
    pipeline_outcome: str = "unknown"
    candidates: list[CandidateDiagnostic] = field(default_factory=list)

    def log_summary(self, *, user_id: UUID | None = None, conversation_id: UUID | None = None) -> None:
        """Emit a structured summary for operational debugging."""
        logger.info(
            "outfit_selection_pipeline "
            "user_id=%s conversation_id=%s outcome=%s "
            "engine_candidates=%d evaluated=%d reports=%d valid_reports=%d invalid_reports=%d "
            "selected_index=%s winning_quality=%s winning_intelligence=%s winning_engine=%s "
            "locked_items=%d renderable_items=%d index_items=%d index_buckets=%s context_items=%d "
            "validation_state=%s validation_passed=%s validation_reason=%s",
            str(user_id) if user_id is not None else None,
            str(conversation_id) if conversation_id is not None else None,
            self.pipeline_outcome,
            self.engine_candidate_count,
            self.evaluated_candidate_count,
            self.evaluation_report_count,
            self.valid_report_count,
            self.invalid_report_count,
            self.selected_candidate_index,
            self.winning_quality_score,
            self.winning_intelligence_score,
            self.winning_engine_score,
            self.locked_item_count,
            self.renderable_item_count,
            self.wardrobe_index_item_count,
            self.wardrobe_index_bucket_counts,
            self.wardrobe_context_item_count,
            self.validation_state,
            self.validation_passed,
            self.validation_reason,
        )
        for candidate in self.candidates:
            logger.info(
                "outfit_selection_candidate index=%d selected=%s engine_score=%.3f "
                "quality_score=%s intelligence_score=%s items=%s names=%s rejection_reason=%r",
                candidate.candidate_index,
                candidate.selected,
                candidate.engine_score,
                candidate.quality_score,
                candidate.intelligence_score,
                candidate.item_ids,
                candidate.item_names,
                candidate.rejection_reason,
            )


def build_candidate_diagnostics(
    *,
    candidates: list[OutfitCandidate],
    briefs: list[OutfitCandidateBrief],
    evaluation_reports: list[FashionEvaluationReport],
    selected_index: int | None,
) -> list[CandidateDiagnostic]:
    """Build per-candidate diagnostics including rejection reasons."""
    if not candidates:
        return []

    ranker = OutfitQualityRanker()
    ranked = ranker.rank(candidates=candidates, evaluation_reports=evaluation_reports)
    reports_by_index = {report.candidate_index: report for report in evaluation_reports}
    briefs_by_index = {brief.candidate_index: brief for brief in briefs}
    winner_quality = next(
        (entry.quality_score for entry in ranked if entry.candidate_index == selected_index),
        None,
    ) if selected_index is not None else None

    diagnostics: list[CandidateDiagnostic] = []
    for index, candidate in enumerate(candidates):
        report = reports_by_index.get(index)
        brief = briefs_by_index.get(index)
        ranked_entry = next((entry for entry in ranked if entry.candidate_index == index), None)
        item_names = tuple(
            item.get("name", "").strip()
            for item in (brief.items if brief is not None else [])
            if item.get("name", "").strip()
        )
        rejection_reason: str | None = None
        if selected_index is not None and index != selected_index:
            if ranked_entry is not None and winner_quality is not None:
                rejection_reason = (
                    f"Lower composite quality score "
                    f"({ranked_entry.quality_score:.2f} vs {winner_quality:.2f})."
                )
            elif report is not None and selected_index is not None:
                winner_report = reports_by_index.get(selected_index)
                if winner_report is not None:
                    rejection_reason = (
                        f"Lower intelligence score "
                        f"({report.overall_score:.2f} vs {winner_report.overall_score:.2f})."
                    )
            else:
                rejection_reason = "Not selected by ranking."
        diagnostics.append(
            CandidateDiagnostic(
                candidate_index=index,
                item_ids=tuple(str(item_id) for item_id in candidate.item_ids),
                item_names=item_names,
                engine_score=candidate.score,
                intelligence_score=report.overall_score if report is not None else None,
                quality_score=ranked_entry.quality_score if ranked_entry is not None else None,
                selected=index == selected_index,
                rejection_reason=rejection_reason,
            )
        )
    return diagnostics


def classify_evaluation_reports(
    reports: list[FashionEvaluationReport],
) -> tuple[int, int]:
    """Classify evaluation reports as structurally valid or invalid."""
    valid = 0
    invalid = 0
    for report in reports:
        if report.item_ids and report.overall_score >= 0.0:
            valid += 1
        else:
            invalid += 1
    return valid, invalid


def populate_index_diagnostics(
    diagnostics: OutfitSelectionDiagnostics,
    *,
    wardrobe_index: WardrobeIndex | None,
    wardrobe_context_item_count: int,
) -> None:
    """Attach wardrobe index and context counts."""
    diagnostics.wardrobe_context_item_count = wardrobe_context_item_count
    if wardrobe_index is None:
        return
    diagnostics.wardrobe_index_item_count = wardrobe_index.total_items
    diagnostics.wardrobe_index_bucket_counts = wardrobe_index.bucket_counts()


def finalize_validation_diagnostics(
    diagnostics: OutfitSelectionDiagnostics,
    *,
    validation: OutfitRecommendationValidation,
) -> None:
    """Record post-selection validation outcome."""
    diagnostics.validation_state = "PASSED" if validation.is_valid else "FAILED"
    diagnostics.validation_passed = validation.is_valid
    diagnostics.validation_reason = (
        validation.reason.value if validation.reason is not None else None
    )


def map_validation_to_pipeline_outcome(
    *,
    outfit_candidate: OutfitCandidate | None,
    validation: OutfitRecommendationValidation | None,
) -> str:
    """Map pipeline state to a concise outcome label."""
    if outfit_candidate is None:
        return "no_engine_candidate"
    if validation is None:
        return "candidate_selected_pending_final_validation"
    if validation.is_valid:
        return "candidate_selected_validated"
    if validation.reason == OutfitRecommendationFailureReason.INCOMPLETE_LOCKED_ITEMS:
        return "candidate_selected_renderable_items_missing"
    if validation.reason == OutfitRecommendationFailureReason.MISSING_RENDERABLE_ITEMS:
        return "candidate_selected_missing_item_metadata"
    return f"candidate_selected_validation_failed:{validation.reason.value if validation.reason else 'unknown'}"


def log_outfit_refinement_diagnostics(
    *,
    conversation_id: UUID | None,
    source: str,
    requested_slots: tuple[str, ...] = (),
    locked_item_ids: tuple[UUID, ...] = (),
    original_item_ids: tuple[UUID, ...] = (),
    resulting_item_ids: tuple[UUID, ...] = (),
    replace_existing: bool = False,
    wardrobe_gap: bool = False,
) -> None:
    """Log slot-specific refinement inputs and garment changes."""
    original = set(original_item_ids)
    resulting = set(resulting_item_ids)
    changed = sorted(original.symmetric_difference(resulting), key=str)
    unlocked = requested_slots or ("unknown",)
    logger.info(
        "outfit_refinement_diagnostics "
        "conversation_id=%s source=%s requested_slots=%s unlocked_slots=%s "
        "locked_item_ids=%s original_item_ids=%s resulting_item_ids=%s "
        "changed_item_ids=%s replace_existing=%s wardrobe_gap=%s",
        str(conversation_id) if conversation_id is not None else None,
        source,
        list(requested_slots),
        list(unlocked),
        [str(item_id) for item_id in locked_item_ids],
        [str(item_id) for item_id in original_item_ids],
        [str(item_id) for item_id in resulting_item_ids],
        [str(item_id) for item_id in changed],
        replace_existing,
        wardrobe_gap,
    )
