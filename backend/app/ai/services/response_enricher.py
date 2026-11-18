"""Enrich validated Adèle responses with deterministic metadata and gaps."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.prompt_output import AdellePromptOutput
from app.ai.schemas.recommendation_constants import (
    CONTEXT_VERSION,
    KNOWN_RECOMMENDATION_SOURCES,
    PROMPT_VERSION,
    RECOMMENDATION_VERSION,
    RecommendationPriority,
)
from app.ai.schemas.structured_response import (
    AdelleStructuredResponse,
    ConfidenceBreakdown,
    GeneratedOutfitRecommendation,
    ItemRecommendationDetail,
    OutfitRecommendationDetail,
    RecommendationExplainability,
    RecommendationExplanation,
    RecommendationMetadata,
    ShoppingRecommendation,
)
from app.ai.schemas.wardrobe_context import WardrobeContext
from app.ai.services.wardrobe_gap_analyzer import WardrobeGapAnalyzer
from app.ai.services.wardrobe_insight_curator import WardrobeInsightCurator


class ResponseEnricher:
    """Augment validated LLM output with deterministic intelligence."""

    def __init__(
        self,
        *,
        gap_analyzer: WardrobeGapAnalyzer | None = None,
        insight_curator: WardrobeInsightCurator | None = None,
    ) -> None:
        self._gap_analyzer = gap_analyzer or WardrobeGapAnalyzer()
        self._insight_curator = insight_curator or WardrobeInsightCurator()

    def enrich(
        self,
        output: AdellePromptOutput,
        *,
        wardrobe_context: WardrobeContext,
        model_name: str,
        intent: AdelleIntent,
    ) -> AdellePromptOutput:
        """Merge LLM output with wardrobe-derived structured intelligence."""
        structured = AdelleStructuredResponse.model_validate(
            output.model_dump(exclude={"assistant_message"})
        )

        item_recommendations = self._ensure_item_recommendations(structured, wardrobe_context)
        outfit_recommendations = self._ensure_outfit_recommendations(structured, wardrobe_context)
        shopping_recommendations = self._ensure_structured_shopping(structured)
        if intent == AdelleIntent.SHOPPING_RECOMMENDATION:
            shopping_recommendations = self._insight_curator.curate_shopping(
                shopping_recommendations,
                context=wardrobe_context,
            )

        recommended_item_ids = self._sync_item_ids(structured.recommended_item_ids, item_recommendations)
        recommended_outfit_ids = self._sync_outfit_ids(
            structured.recommended_outfit_ids,
            outfit_recommendations,
        )

        confidence_breakdown = self._ensure_confidence_breakdown(structured)
        explainability = self._build_explainability(
            structured,
            item_recommendations,
            outfit_recommendations,
            wardrobe_context,
        )
        wardrobe_gaps = structured.wardrobe_gaps
        if wardrobe_gaps is None and intent == AdelleIntent.SHOPPING_RECOMMENDATION:
            wardrobe_gaps = self._gap_analyzer.analyze(wardrobe_context)

        if wardrobe_gaps is not None and intent == AdelleIntent.SHOPPING_RECOMMENDATION:
            curated = self._insight_curator.curate_gaps(wardrobe_gaps, context=wardrobe_context)
            wardrobe_gaps = curated.analysis

        missing_categories = structured.missing_categories
        if wardrobe_gaps is not None and not missing_categories:
            missing_categories = list(wardrobe_gaps.missing_categories)

        explanations = self._ensure_explanations(
            structured.explanations,
            item_recommendations,
            outfit_recommendations,
            shopping_recommendations,
            intent,
        )

        metadata = RecommendationMetadata(
            generated_at=datetime.now(timezone.utc),
            model_name=model_name,
            recommendation_version=RECOMMENDATION_VERSION,
            prompt_version=PROMPT_VERSION,
            context_version=CONTEXT_VERSION,
        )

        enriched = AdelleStructuredResponse(
            recommended_item_ids=recommended_item_ids,
            recommended_outfit_ids=recommended_outfit_ids,
            missing_categories=missing_categories,
            shopping_recommendations=shopping_recommendations,
            explanations=explanations,
            confidence=confidence_breakdown.overall_confidence,
            item_recommendations=item_recommendations,
            outfit_recommendations=outfit_recommendations,
            generated_outfit=self._ensure_generated_outfit(structured),
            confidence_breakdown=confidence_breakdown,
            explainability=explainability,
            wardrobe_gaps=wardrobe_gaps,
            recommendation_metadata=metadata,
        )

        return AdellePromptOutput(
            assistant_message=output.assistant_message,
            **enriched.model_dump(),
        )

    def _ensure_item_recommendations(
        self,
        structured: AdelleStructuredResponse,
        wardrobe_context: WardrobeContext,
    ) -> list[ItemRecommendationDetail]:
        if structured.item_recommendations:
            return structured.item_recommendations

        explanation_by_item = {
            entry.item_id: entry
            for entry in structured.explanations
            if entry.item_id is not None
        }
        overall_confidence = structured.confidence or 0.7
        style_profiles = self._style_profiles_from_context(wardrobe_context)
        preferences = self._preferences_from_context(wardrobe_context)

        recommendations: list[ItemRecommendationDetail] = []
        for index, item_id in enumerate(structured.recommended_item_ids):
            explanation_entry = explanation_by_item.get(item_id)
            explanation = (
                explanation_entry.explanation
                if explanation_entry is not None
                else "Selected because it fits the current styling request and wardrobe context."
            )
            score = max(0.5, overall_confidence - index * 0.03)
            recommendations.append(
                ItemRecommendationDetail(
                    item_id=item_id,
                    recommendation_score=score,
                    confidence=overall_confidence,
                    recommendation_priority=self._priority_from_score(score),
                    match_factors=["llm_reasoning"],
                    explanation=explanation,
                    generated_from=self._sources_from_explanation(explanation_entry),
                    style_profiles_used=(
                        explanation_entry.style_profiles_used if explanation_entry else style_profiles
                    ),
                    colors_considered=(
                        explanation_entry.colors_influenced if explanation_entry else []
                    ),
                    preferences_considered=(
                        explanation_entry.preferences_considered
                        if explanation_entry
                        else preferences
                    ),
                )
            )
        return recommendations

    @staticmethod
    def _ensure_generated_outfit(
        structured: AdelleStructuredResponse,
    ) -> GeneratedOutfitRecommendation | None:
        return structured.generated_outfit

    def _ensure_outfit_recommendations(
        self,
        structured: AdelleStructuredResponse,
        wardrobe_context: WardrobeContext,
    ) -> list[OutfitRecommendationDetail]:
        if structured.outfit_recommendations:
            return structured.outfit_recommendations

        explanation_by_outfit = {
            entry.outfit_id: entry
            for entry in structured.explanations
            if entry.outfit_id is not None
        }
        overall_confidence = structured.confidence or 0.7
        style_profiles = self._style_profiles_from_context(wardrobe_context)

        recommendations: list[OutfitRecommendationDetail] = []
        for index, outfit_id in enumerate(structured.recommended_outfit_ids):
            explanation_entry = explanation_by_outfit.get(outfit_id)
            explanation = (
                explanation_entry.explanation
                if explanation_entry is not None
                else "Selected because this saved outfit matches the requested styling context."
            )
            score = max(0.5, overall_confidence - index * 0.03)
            recommendations.append(
                OutfitRecommendationDetail(
                    outfit_id=outfit_id,
                    overall_score=score,
                    style_score=score,
                    color_score=max(0.4, score - 0.05),
                    season_score=max(0.4, score - 0.05),
                    occasion_score=max(0.4, score - 0.05),
                    explanation=explanation,
                    generated_from=self._sources_from_explanation(explanation_entry),
                    style_profiles_used=(
                        explanation_entry.style_profiles_used if explanation_entry else style_profiles
                    ),
                    colors_considered=(
                        explanation_entry.colors_influenced if explanation_entry else []
                    ),
                    preferences_considered=(
                        explanation_entry.preferences_considered
                        if explanation_entry
                        else self._preferences_from_context(wardrobe_context)
                    ),
                )
            )
        return recommendations

    @staticmethod
    def _ensure_structured_shopping(
        structured: AdelleStructuredResponse,
    ) -> list[ShoppingRecommendation]:
        normalized: list[ShoppingRecommendation] = []
        for recommendation in structured.shopping_recommendations:
            normalized.append(
                ShoppingRecommendation(
                    suggestion=recommendation.suggestion,
                    reasoning=recommendation.reasoning,
                    category=recommendation.category,
                    priority=recommendation.priority or RecommendationPriority.MEDIUM,
                    related_styles=list(recommendation.related_styles),
                    estimated_impact=recommendation.estimated_impact,
                    generated_from=list(recommendation.generated_from)
                    or ["wardrobe_statistics", "llm_reasoning"],
                )
            )
        return normalized

    @staticmethod
    def _ensure_confidence_breakdown(structured: AdelleStructuredResponse) -> ConfidenceBreakdown:
        if structured.confidence_breakdown is not None:
            return structured.confidence_breakdown
        overall = structured.confidence if structured.confidence is not None else 0.7
        return ConfidenceBreakdown(
            overall_confidence=overall,
            style_confidence=overall,
            color_confidence=max(0.0, overall - 0.05),
            occasion_confidence=max(0.0, overall - 0.05),
        )

    def _build_explainability(
        self,
        structured: AdelleStructuredResponse,
        item_recommendations: list[ItemRecommendationDetail],
        outfit_recommendations: list[OutfitRecommendationDetail],
        wardrobe_context: WardrobeContext,
    ) -> RecommendationExplainability:
        if structured.explainability is not None:
            return structured.explainability

        colors: set[str] = set()
        style_profiles: set[str] = set()
        influencing_items: set[UUID] = set()
        preferences: set[str] = set()
        sources: set[str] = set()

        for recommendation in (*item_recommendations, *outfit_recommendations):
            colors.update(recommendation.colors_considered)
            style_profiles.update(recommendation.style_profiles_used)
            influencing_items.update(recommendation.influencing_item_ids)
            preferences.update(recommendation.preferences_considered)
            sources.update(recommendation.generated_from)

        for explanation in structured.explanations:
            colors.update(explanation.colors_influenced)
            style_profiles.update(explanation.style_profiles_used)
            preferences.update(explanation.preferences_considered)
            sources.update(explanation.generated_from)

        preferences.update(self._preferences_from_context(wardrobe_context))
        style_profiles.update(self._style_profiles_from_context(wardrobe_context))
        if wardrobe_context.user_preferences.requested_style:
            sources.add("requested_style")

        summary = None
        if item_recommendations or outfit_recommendations:
            summary = "Recommendations combine wardrobe context, user preferences, and styling rules."

        return RecommendationExplainability(
            summary=summary,
            colors_influenced=sorted(colors),
            style_profiles_used=sorted(style_profiles),
            influencing_item_ids=sorted(influencing_items, key=str),
            preferences_considered=sorted(preferences),
            generated_from=sorted(source for source in sources if source in KNOWN_RECOMMENDATION_SOURCES),
        )

    @staticmethod
    def _ensure_explanations(
        existing: list[RecommendationExplanation],
        item_recommendations: list[ItemRecommendationDetail],
        outfit_recommendations: list[OutfitRecommendationDetail],
        shopping_recommendations: list[ShoppingRecommendation],
        intent: AdelleIntent,
    ) -> list[RecommendationExplanation]:
        explanations = list(existing)
        explained_items = {entry.item_id for entry in explanations if entry.item_id is not None}
        explained_outfits = {entry.outfit_id for entry in explanations if entry.outfit_id is not None}

        for recommendation in item_recommendations:
            if recommendation.item_id in explained_items:
                continue
            explanations.append(
                RecommendationExplanation(
                    item_id=recommendation.item_id,
                    explanation=recommendation.explanation,
                    colors_influenced=list(recommendation.colors_considered),
                    style_profiles_used=list(recommendation.style_profiles_used),
                    preferences_considered=list(recommendation.preferences_considered),
                    generated_from=list(recommendation.generated_from),
                )
            )

        for recommendation in outfit_recommendations:
            if recommendation.outfit_id in explained_outfits:
                continue
            explanations.append(
                RecommendationExplanation(
                    outfit_id=recommendation.outfit_id,
                    explanation=recommendation.explanation,
                    colors_influenced=list(recommendation.colors_considered),
                    style_profiles_used=list(recommendation.style_profiles_used),
                    preferences_considered=list(recommendation.preferences_considered),
                    generated_from=list(recommendation.generated_from),
                )
            )

        if intent == AdelleIntent.SHOPPING_RECOMMENDATION and shopping_recommendations:
            has_general = any(
                entry.item_id is None and entry.outfit_id is None for entry in explanations
            )
            if not has_general:
                explanations.append(
                    RecommendationExplanation(
                        explanation="Shopping suggestions address structured wardrobe gaps.",
                        generated_from=["wardrobe_statistics", "llm_reasoning"],
                    )
                )

        return explanations

    @staticmethod
    def _sync_item_ids(
        legacy_ids: list[UUID],
        recommendations: list[ItemRecommendationDetail],
    ) -> list[UUID]:
        if legacy_ids:
            return legacy_ids
        return [entry.item_id for entry in recommendations]

    @staticmethod
    def _sync_outfit_ids(
        legacy_ids: list[UUID],
        recommendations: list[OutfitRecommendationDetail],
    ) -> list[UUID]:
        if legacy_ids:
            return legacy_ids
        return [entry.outfit_id for entry in recommendations]

    @staticmethod
    def _priority_from_score(score: float) -> RecommendationPriority:
        if score >= 0.85:
            return RecommendationPriority.HIGH
        if score >= 0.65:
            return RecommendationPriority.MEDIUM
        return RecommendationPriority.LOW

    @staticmethod
    def _style_profiles_from_context(context: WardrobeContext) -> list[str]:
        profiles: list[str] = []
        if context.user_preferences.requested_style:
            profiles.append(context.user_preferences.requested_style)
        for ranking in context.user_preferences.style_rankings:
            if ranking.style_id not in profiles:
                profiles.append(ranking.style_id)
        if context.style_knowledge is not None:
            for profile in context.style_knowledge.style_profiles:
                if profile.id not in profiles:
                    profiles.append(profile.id)
        return profiles

    @staticmethod
    def _preferences_from_context(context: WardrobeContext) -> list[str]:
        preferences: list[str] = []
        if context.user_preferences.requested_style:
            preferences.append(f"requested_style:{context.user_preferences.requested_style}")
        if context.user_preferences.requested_occasion:
            preferences.append(f"requested_occasion:{context.user_preferences.requested_occasion}")
        if context.user_preferences.requested_season:
            preferences.append(f"requested_season:{context.user_preferences.requested_season}")
        for color in context.user_preferences.favorite_colors:
            preferences.append(f"favorite_color:{color}")
        for style in context.user_preferences.favorite_styles:
            preferences.append(f"favorite_style:{style}")
        return preferences

    @staticmethod
    def _sources_from_explanation(
        explanation: RecommendationExplanation | None,
    ) -> list[str]:
        if explanation is None or not explanation.generated_from:
            return ["llm_reasoning"]
        return list(explanation.generated_from)
