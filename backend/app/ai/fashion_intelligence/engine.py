"""Hybrid fashion intelligence engine for outfit candidate evaluation."""

from __future__ import annotations

from app.ai.fashion_intelligence.registry import FashionEvaluatorRegistry, get_fashion_evaluator_registry
from app.ai.fashion_intelligence.schemas import (
    CandidateEvaluationContext,
    DimensionScores,
    FashionEvaluationReport,
)
from app.ai.fashion_intelligence.weights import WeightEngine
from app.ai.preference_learning.schemas import UserPreferenceProfile
from app.ai.wardrobe_intelligence.schemas import GoalProfile, WardrobeAnalysis
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
from app.ai.schemas.wardrobe_context import WardrobeContext


class OutfitFashionIntelligenceEngine:
    """Evaluate outfit candidates using modular fashion theory evaluators."""

    def __init__(
        self,
        *,
        evaluator_registry: FashionEvaluatorRegistry | None = None,
        weight_engine: WeightEngine | None = None,
    ) -> None:
        self._evaluator_registry = evaluator_registry or get_fashion_evaluator_registry()
        self._weight_engine = weight_engine or WeightEngine()

    def evaluate_candidates(
        self,
        *,
        candidates: list[OutfitCandidateBrief],
        context: CandidateEvaluationContext,
    ) -> list[FashionEvaluationReport]:
        """Produce a fashion evaluation report for every candidate."""
        preference_strength = 0.0
        if context.user_preference_profile is not None and context.user_preference_profile.has_signals():
            preference_strength = 0.75
        profile = self._weight_engine.resolve_profile(
            context.occasion,
            context.style,
            creativity_level=context.creativity_level,
            color_emphasis=context.color_emphasis,
            preference_signal_strength=preference_strength,
        )
        reports: list[FashionEvaluationReport] = []
        for candidate in candidates:
            reports.append(self._evaluate_candidate(candidate, context, profile))
        reports.sort(key=lambda report: report.overall_score, reverse=True)
        return reports

    @staticmethod
    def build_context(
        *,
        user_message: str,
        occasion: str | None,
        season: str | None,
        style: str | None,
        creativity_level: int | None,
        wardrobe_context: WardrobeContext | None = None,
        color_strategy: str | None = None,
        color_strategy_reason: str | None = None,
        color_emphasis: float = 0.35,
        user_preference_profile: UserPreferenceProfile | None = None,
        wardrobe_analysis: WardrobeAnalysis | None = None,
        goal_profile: GoalProfile | None = None,
    ) -> CandidateEvaluationContext:
        """Build evaluation context from conversation and wardrobe preferences."""
        favorites = wardrobe_context.user_preferences if wardrobe_context else None
        profile = user_preference_profile
        if profile is None and wardrobe_context is not None:
            profile = getattr(wardrobe_context, "user_preference_profile", None)
        analysis = wardrobe_analysis
        if analysis is None and wardrobe_context is not None:
            analysis = getattr(wardrobe_context, "wardrobe_analysis", None)
        goals = goal_profile
        if goals is None and wardrobe_context is not None:
            goals = getattr(wardrobe_context, "goal_profile", None)
        favorite_colors = list(favorites.favorite_colors) if favorites else []
        avoided_colors = list(favorites.avoided_colors) if favorites else []
        favorite_styles = list(favorites.favorite_styles) if favorites else []
        avoided_styles = list(favorites.avoided_styles) if favorites else []
        if profile is not None and profile.has_signals():
            favorite_colors = profile.flatten_favorite_colors() or favorite_colors
            avoided_colors = profile.flatten_disliked_colors() or avoided_colors
            favorite_styles = profile.flatten_preferred_styles() or favorite_styles

        calendar_occasion = None
        calendar_dress_code = None
        scheduled_events_prompt = None
        styling_target_date = None
        if wardrobe_context is not None:
            styling_target_date = wardrobe_context.styling_target_date
            scheduled_events_prompt = wardrobe_context.scheduled_events_prompt() or None
            if wardrobe_context.calendar_event is not None:
                calendar_occasion = wardrobe_context.calendar_event.occasion
                calendar_dress_code = wardrobe_context.calendar_event.dress_code
            if styling_target_date is not None and calendar_occasion:
                occasion = calendar_occasion

        return CandidateEvaluationContext(
            user_message=user_message,
            occasion=occasion,
            season=season,
            style=style,
            creativity_level=creativity_level,
            favorite_colors=favorite_colors,
            avoided_colors=avoided_colors,
            favorite_styles=favorite_styles,
            avoided_styles=avoided_styles,
            color_strategy=color_strategy,
            color_strategy_reason=color_strategy_reason,
            color_emphasis=color_emphasis,
            user_preference_profile=profile,
            wardrobe_analysis=analysis,
            goal_profile=goals,
            calendar_occasion=calendar_occasion,
            calendar_dress_code=calendar_dress_code,
            scheduled_events_prompt=scheduled_events_prompt,
            styling_target_date=styling_target_date,
        )

    def _evaluate_candidate(
        self,
        candidate: OutfitCandidateBrief,
        context: CandidateEvaluationContext,
        profile,
    ) -> FashionEvaluationReport:
        module_results = [
            evaluator.evaluate(candidate, context)
            for evaluator in self._evaluator_registry.list_evaluators()
        ]
        dimensions = DimensionScores()
        for result in module_results:
            evaluator = next(
                (
                    entry
                    for entry in self._evaluator_registry.list_evaluators()
                    if entry.module_id == result.module_id
                ),
                None,
            )
            if evaluator is not None:
                setattr(dimensions, evaluator.dimension_key, result.score)

        overall = self._weight_engine.compute_overall(dimensions, profile)
        principles = [
            principle
            for result in module_results
            for principle in result.applied_principles
        ]
        return FashionEvaluationReport(
            candidate_index=candidate.candidate_index,
            item_ids=list(candidate.item_ids),
            engine_score=candidate.engine_score,
            dimension_scores=dimensions,
            overall_score=overall,
            module_results=module_results,
            applied_principles=principles[:12],
            weight_profile=profile.profile_id,
        )
