"""Diagnostics for the outfit selection pipeline and validation gap."""

from uuid import UUID

import pytest

from app.ai.fashion_intelligence.engine import OutfitFashionIntelligenceEngine
from app.ai.fashion_intelligence.selection import resolve_outfit_selection
from app.ai.fashion_reasoning.candidate_builder import build_candidate_briefs
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.outfit_selection_diagnostics import (
    build_candidate_diagnostics,
    classify_evaluation_reports,
    finalize_validation_diagnostics,
    populate_index_diagnostics,
    OutfitSelectionDiagnostics,
)
from app.ai.recommendation.renderable_outfit_resolver import RenderableOutfitResolver
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import parse_user_outfit_constraints
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.services.adelle_service import AdelleService
from app.ai.services.outfit_recommendation_validator import (
    OutfitRecommendationFailureReason,
    OutfitRecommendationValidation,
    validate_outfit_recommendation,
)
from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex


def _item(uid: str, category: str, name: str, color: str = "navy") -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID(uid),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


def _index_with_shoe_only_in_index() -> WardrobeIndex:
    return WardrobeIndex(
        user_id=UUID("99999999-9999-4999-8999-999999999999"),
        version_token="test",
        garments=(
            IndexedGarment(
                item=_item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                bucket="top",
            ),
            IndexedGarment(
                item=_item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
                bucket="bottom",
            ),
            IndexedGarment(
                item=_item("11111111-1111-4111-8111-111111111104", "Shoes", "Nude Loafers", "nude"),
                bucket="shoe",
            ),
        ),
        total_items=3,
    )


class TestOutfitSelectionPipelineDiagnostics:
    """Reproduce the post-Phase-5 failure path without changing selection behavior."""

    def test_engine_generates_candidates_when_shoes_only_in_index(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
            ],
        )
        wardrobe_index = _index_with_shoe_only_in_index()
        constraints = parse_user_outfit_constraints(
            "Help me build a complete outfit from my wardrobe today.",
            wardrobe_items=wardrobe_index.all_items(),
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = [
            candidate
            for candidate in engine.generate_candidates(
                wardrobe_context=wardrobe,
                occasion=None,
                season=None,
                style=None,
                user_constraints=constraints,
                wardrobe_index=wardrobe_index,
                limit=12,
            )
            if candidate.item_ids
        ]
        assert len(candidates) >= 1
        assert engine.last_diagnostics is not None
        assert engine.last_diagnostics.candidates_accepted >= 1
        assert wardrobe_index.bucket_counts()["shoe"] == 1

    def test_fashion_intelligence_evaluates_all_engine_candidates(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
            ],
        )
        wardrobe_index = _index_with_shoe_only_in_index()
        constraints = parse_user_outfit_constraints(
            "Help me build a complete outfit from my wardrobe today.",
            wardrobe_items=wardrobe_index.all_items(),
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = [
            candidate
            for candidate in engine.generate_candidates(
                wardrobe_context=wardrobe,
                occasion=None,
                season=None,
                style=None,
                user_constraints=constraints,
                wardrobe_index=wardrobe_index,
                limit=12,
            )
            if candidate.item_ids
        ]
        items_by_id = {item.id: item for item in wardrobe_index.all_items()}
        briefs = build_candidate_briefs(
            candidates=candidates,
            wardrobe_context=wardrobe,
            items_by_id=items_by_id,
        )
        fi_engine = OutfitFashionIntelligenceEngine()
        context = OutfitFashionIntelligenceEngine.build_context(
            user_message="complete outfit please",
            occasion=None,
            season=None,
            style=None,
            creativity_level=2,
            wardrobe_context=wardrobe,
        )
        reports = fi_engine.evaluate_candidates(candidates=briefs, context=context)
        valid_count, invalid_count = classify_evaluation_reports(reports)
        assert len(reports) == len(candidates)
        assert valid_count == len(candidates)
        assert invalid_count == 0

    def test_validation_passes_when_items_resolved_from_wardrobe_index(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
            ],
        )
        wardrobe_index = _index_with_shoe_only_in_index()
        constraints = parse_user_outfit_constraints(
            "Help me build a complete outfit from my wardrobe today.",
            wardrobe_items=wardrobe_index.all_items(),
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = [
            candidate
            for candidate in engine.generate_candidates(
                wardrobe_context=wardrobe,
                occasion=None,
                season=None,
                style=None,
                user_constraints=constraints,
                wardrobe_index=wardrobe_index,
                limit=12,
            )
            if candidate.item_ids
        ]
        items_by_id = {item.id: item for item in wardrobe_index.all_items()}
        briefs = build_candidate_briefs(
            candidates=candidates,
            wardrobe_context=wardrobe,
            items_by_id=items_by_id,
        )
        fi_engine = OutfitFashionIntelligenceEngine()
        context = OutfitFashionIntelligenceEngine.build_context(
            user_message="complete outfit please",
            occasion=None,
            season=None,
            style=None,
            creativity_level=2,
            wardrobe_context=wardrobe,
        )
        reports = fi_engine.evaluate_candidates(candidates=briefs, context=context)
        selection = resolve_outfit_selection(candidates=candidates, evaluation_reports=reports)
        winner = candidates[selection.selected_candidate_index]
        locked_outfit_items = tuple(
            RenderableOutfitResolver().resolve_items(
                winner.item_ids,
                wardrobe_index=wardrobe_index,
            )
        )
        validation = validate_outfit_recommendation(
            outfit_candidate=winner,
            locked_item_ids=winner.item_ids,
            locked_outfit_items=locked_outfit_items,
        )
        assert len(winner.item_ids) == 3
        assert len(locked_outfit_items) == 3
        assert validation.is_valid is True

    def test_context_only_resolution_still_fails_for_index_only_items(self) -> None:
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item("11111111-1111-4111-8111-111111111101", "Tops", "White Blouse", "white"),
                _item("11111111-1111-4111-8111-111111111102", "Trousers", "Black Pants", "black"),
            ],
        )
        wardrobe_index = _index_with_shoe_only_in_index()
        constraints = parse_user_outfit_constraints(
            "Help me build a complete outfit from my wardrobe today.",
            wardrobe_items=wardrobe_index.all_items(),
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = [
            candidate
            for candidate in engine.generate_candidates(
                wardrobe_context=wardrobe,
                occasion=None,
                season=None,
                style=None,
                user_constraints=constraints,
                wardrobe_index=wardrobe_index,
                limit=12,
            )
            if candidate.item_ids
        ]
        winner = candidates[0]
        locked_outfit_items = tuple(
            AdelleService._selected_outfit_items(wardrobe, winner.item_ids)
        )
        validation = validate_outfit_recommendation(
            outfit_candidate=winner,
            locked_item_ids=winner.item_ids,
            locked_outfit_items=locked_outfit_items,
        )
        assert validation.is_valid is False
        assert validation.reason == OutfitRecommendationFailureReason.INCOMPLETE_LOCKED_ITEMS

    def test_validation_reason_surfaces_when_outfit_was_selected(self) -> None:
        from app.ai.recommendation.outfit_engine_diagnostics import OutfitEngineDiagnostics

        diagnostics = OutfitEngineDiagnostics(
            engine_item_count=3,
            candidates_accepted=3,
            bucket_counts={"top": 1, "bottom": 1, "shoe": 1},
        )

        class _EngineStub:
            last_diagnostics = diagnostics

        masked_reason = AdelleService._resolve_incomplete_outfit_reason(
            outfit_candidate_engine=_EngineStub(),  # type: ignore[arg-type]
            validation_reason=OutfitRecommendationFailureReason.INCOMPLETE_LOCKED_ITEMS,
            require_complete_outfit=True,
            outfit_selected=True,
        )
        assert masked_reason == "incomplete_locked_items"

    def test_engine_diagnostics_used_when_no_outfit_was_selected(self) -> None:
        from app.ai.recommendation.outfit_engine_diagnostics import OutfitEngineDiagnostics

        diagnostics = OutfitEngineDiagnostics(
            engine_item_count=3,
            candidates_accepted=0,
            bucket_counts={"top": 1, "bottom": 1, "shoe": 0},
        )

        class _EngineStub:
            last_diagnostics = diagnostics

        masked_reason = AdelleService._resolve_incomplete_outfit_reason(
            outfit_candidate_engine=_EngineStub(),  # type: ignore[arg-type]
            validation_reason=None,
            require_complete_outfit=True,
            outfit_selected=False,
        )
        assert masked_reason == "missing_footwear"

    def test_candidate_diagnostics_include_rejection_reasons(self) -> None:
        candidates = [
            OutfitCandidate(item_ids=(UUID(int=1),), score=0.4, rationale_tags=()),
            OutfitCandidate(item_ids=(UUID(int=2),), score=0.9, rationale_tags=()),
        ]
        from app.ai.fashion_intelligence.schemas import FashionEvaluationReport

        reports = [
            FashionEvaluationReport(
                candidate_index=0,
                item_ids=[UUID(int=1)],
                overall_score=0.5,
            ),
            FashionEvaluationReport(
                candidate_index=1,
                item_ids=[UUID(int=2)],
                overall_score=0.8,
            ),
        ]
        diagnostics = build_candidate_diagnostics(
            candidates=candidates,
            briefs=[],
            evaluation_reports=reports,
            selected_index=1,
        )
        rejected = next(entry for entry in diagnostics if entry.candidate_index == 0)
        assert rejected.rejection_reason is not None
        assert "Lower" in rejected.rejection_reason

    def test_index_diagnostics_capture_bucket_counts(self) -> None:
        diagnostics = OutfitSelectionDiagnostics()
        populate_index_diagnostics(
            diagnostics,
            wardrobe_index=_index_with_shoe_only_in_index(),
            wardrobe_context_item_count=2,
        )
        assert diagnostics.wardrobe_index_item_count == 3
        assert diagnostics.wardrobe_index_bucket_counts["shoe"] == 1
        assert diagnostics.wardrobe_context_item_count == 2

    def test_validation_state_distinguishes_not_run_from_failed(self) -> None:
        diagnostics = OutfitSelectionDiagnostics()
        assert diagnostics.validation_state == "NOT_RUN"
        assert diagnostics.validation_passed is False

        finalize_validation_diagnostics(
            diagnostics,
            validation=OutfitRecommendationValidation(
                is_valid=False,
                reason=OutfitRecommendationFailureReason.INCOMPLETE_LOCKED_ITEMS,
            ),
        )

        assert diagnostics.validation_state == "FAILED"
        assert diagnostics.validation_passed is False
        assert diagnostics.validation_reason == "incomplete_locked_items"
