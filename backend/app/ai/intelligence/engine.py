"""Orchestrates deterministic fashion intelligence into a stylist brief."""

from __future__ import annotations

from uuid import UUID

from app.ai.intelligence.color_composition import ColorCompositionResolver
from app.ai.intelligence.color_harmony import ColorHarmonyEvaluator
from app.ai.intelligence.color_strategy import ColorStrategyResolver
from app.ai.intelligence.creative_request import CreativeRequestDetector
from app.ai.intelligence.creativity import CreativityLevelResolver
from app.ai.intelligence.editorial_scoring import EditorialScoringEvaluator
from app.ai.intelligence.inference import (
    infer_silhouette,
    infer_textures,
    is_statement_candidate,
    normalize_tag_list,
)
from app.ai.intelligence.japanese_color import JapaneseColorEvaluator
from app.ai.intelligence.schemas import (
    AnalyzedItem,
    ColorCompositionMode,
    CreativityLevel,
    FashionScore,
    StylistBrief,
    color_mode_label,
)
from app.ai.intelligence.silhouette_balance import SilhouetteBalanceEvaluator
from app.ai.intelligence.statement_piece import StatementPieceDetector
from app.ai.intelligence.style_profile import StyleProfileEvaluator
from app.ai.intelligence.texture_matching import TextureMatchingEvaluator
from app.ai.intelligence.color_utils import normalize_colors
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import WardrobeContext, WardrobeItemContext
from app.ai.style_knowledge.provider import StyleKnowledgeProvider


class FashionIntelligenceEngine:
    """Build verified stylist briefs from wardrobe context and request signals."""

    def __init__(self, style_knowledge_provider: StyleKnowledgeProvider) -> None:
        self._style_profile_evaluator = StyleProfileEvaluator(style_knowledge_provider)
        self._color_harmony_evaluator = ColorHarmonyEvaluator()
        self._japanese_color_evaluator = JapaneseColorEvaluator()
        self._texture_evaluator = TextureMatchingEvaluator()
        self._silhouette_evaluator = SilhouetteBalanceEvaluator()
        self._statement_detector = StatementPieceDetector()
        self._creativity_resolver = CreativityLevelResolver()
        self._creative_request_detector = CreativeRequestDetector()
        self._color_mode_resolver = ColorCompositionResolver()
        self._color_strategy_resolver = ColorStrategyResolver()
        self._editorial_scoring = EditorialScoringEvaluator()

    def build_brief(
        self,
        *,
        wardrobe_context: WardrobeContext,
        intent: AdelleIntent,
        user_message: str | None = None,
        requested_style: str | None = None,
        requested_occasion: str | None = None,
        requested_season: str | None = None,
        creativity_level: int | None = None,
        focus_item_ids: frozenset[UUID] | None = None,
    ) -> StylistBrief:
        creative_analysis = self._creative_request_detector.analyze(user_message)
        creativity = self._resolve_creativity(
            explicit_level=creativity_level,
            user_message=user_message,
        )
        season = requested_season or wardrobe_context.user_preferences.requested_season
        profile = self._style_profile_evaluator.resolve_profile(
            requested_style or wardrobe_context.user_preferences.requested_style
        )
        items = self._select_items(
            wardrobe_context=wardrobe_context,
            intent=intent,
            focus_item_ids=focus_item_ids,
        )
        analyzed_items = [self._analyze_item(item) for item in items]
        colors = normalize_colors([item.color for item in analyzed_items])
        categories = [item.category for item in analyzed_items]
        tags = [tag for item in analyzed_items for tag in item.tags]
        textures = [texture for item in analyzed_items for texture in item.inferred_textures]
        silhouettes = [item.inferred_silhouette for item in analyzed_items]

        color_mode, color_mode_label_value = self._color_mode_resolver.resolve(
            creativity_level=creativity,
            creative_request=creative_analysis,
            colors=colors,
            season=season,
            theatrical_requested=creative_analysis.theatrical_requested,
        )
        resolved_color_strategy = self._color_strategy_resolver.resolve(
            user_message=user_message,
            occasion=requested_occasion or wardrobe_context.user_preferences.requested_occasion,
            style=requested_style or wardrobe_context.user_preferences.requested_style,
            creativity_level=creativity,
            creative_request=creative_analysis,
        )

        color_score, color_relationship = self._color_harmony_evaluator.evaluate(
            colors,
            creativity_level=creativity,
            style_profile=profile,
            color_mode=color_mode,
        )
        if color_mode == ColorCompositionMode.JAPANESE_HARMONY:
            japanese_score, japanese_relationship = self._japanese_color_evaluator.evaluate(
                colors,
                season=season,
            )
            blended_score = round((color_score.score + japanese_score.score) / 2, 2)
            color_score = color_score.model_copy(
                update={
                    "score": blended_score,
                    "reasons": [*color_score.reasons, *japanese_score.reasons],
                    "applied_rules": [
                        *color_score.applied_rules,
                        *japanese_score.applied_rules,
                    ],
                    "warnings": [*color_score.warnings, *japanese_score.warnings],
                }
            )
            color_relationship = japanese_relationship or color_relationship

        style_score = self._style_profile_evaluator.evaluate(
            profile=profile,
            colors=colors,
            categories=categories,
            creativity_level=creativity,
        )
        texture_score, texture_relationship = self._texture_evaluator.evaluate(
            textures,
            creativity_level=creativity,
            season=season,
        )
        silhouette_score, silhouette_contrast = self._silhouette_evaluator.evaluate(
            silhouettes,
            creativity_level=creativity,
        )
        statement_pieces = self._statement_detector.detect(analyzed_items)
        max_statements = self._creativity_resolver.max_statement_pieces(creativity)
        statement_adjustment, statement_reasons, statement_warnings = (
            self._statement_detector.evaluate_balance(
                statement_pieces=statement_pieces,
                creativity_level=creativity,
                max_allowed=max_statements,
            )
        )
        has_intentional_contrast = bool(silhouette_contrast or texture_relationship)
        creativity_score = self._creativity_resolver.evaluate_behavior(
            creativity_level=creativity,
            statement_piece_count=len(statement_pieces),
            has_intentional_contrast=has_intentional_contrast,
        )

        if statement_adjustment:
            creativity_score = creativity_score.model_copy(
                update={
                    "score": max(
                        0.0,
                        min(10.0, round(creativity_score.score + statement_adjustment, 2)),
                    ),
                    "reasons": [*creativity_score.reasons, *statement_reasons],
                    "warnings": [*creativity_score.warnings, *statement_warnings],
                }
            )

        color_creativity_score = self._editorial_scoring.evaluate_color_creativity(
            creativity_level=creativity,
            color_mode=color_mode,
            color_harmony_score=color_score.score,
            has_intentional_contrast=has_intentional_contrast or bool(color_relationship),
            statement_piece_count=len(statement_pieces),
            theatrical_requested=creative_analysis.theatrical_requested,
        )
        editorial_impact_score = self._editorial_scoring.evaluate_editorial_impact(
            creativity_level=creativity,
            color_mode=color_mode,
            silhouette_score=silhouette_score.score,
            texture_score=texture_score.score,
            statement_piece_count=len(statement_pieces),
            has_intentional_contrast=has_intentional_contrast,
        )

        styling_category = self._resolve_styling_category(
            creativity=creativity,
            color_mode=color_mode,
        )
        editorial_guidance = self._editorial_scoring.build_editorial_guidance(
            creativity_level=creativity,
            color_mode=color_mode,
            styling_category=styling_category,
            theatrical_requested=creative_analysis.theatrical_requested,
        )
        response_style = self._editorial_scoring.build_response_style(
            intent_value=intent.value,
            creativity_level=creativity,
        )

        warnings = [
            *color_score.warnings,
            *style_score.warnings,
            *texture_score.warnings,
            *silhouette_score.warnings,
            *creativity_score.warnings,
            *color_creativity_score.warnings,
            *editorial_impact_score.warnings,
            *self._style_profile_evaluator.detect_conflicts(
                profile=profile,
                categories=categories,
                tags=tags,
            ),
        ]
        missing_data = sorted(
            {
                *color_score.missing_data,
                *style_score.missing_data,
                *texture_score.missing_data,
                *silhouette_score.missing_data,
                "material",
                "fit",
                "silhouette",
                "pattern",
            }
        )
        explanation_goals = self._build_explanation_goals(
            creativity=creativity,
            styling_category=styling_category,
            color_mode=color_mode,
            color_relationship=color_relationship,
            color_strategy=resolved_color_strategy.strategy,
            color_strategy_label=resolved_color_strategy.label,
            silhouette_contrast=silhouette_contrast,
            texture_relationship=texture_relationship,
            statement_pieces=statement_pieces,
            profile_name=profile.name if profile else None,
        )

        fashion_scores = FashionScore(
            color_harmony=color_score,
            silhouette_balance=silhouette_score,
            texture_coordination=texture_score,
            style_profile_fit=style_score,
            creativity=creativity_score,
            color_creativity=color_creativity_score,
            editorial_impact=editorial_impact_score,
        )

        from app.ai.providers.personal_brain import taste_for_prompt

        return StylistBrief(
            creativity_level=creativity.value,
            creativity_label=creativity.label,
            styling_category=styling_category,
            color_composition_mode=color_mode,
            color_composition_label=color_mode_label_value,
            creative_request_signals=list(creative_analysis.signals),
            editorial_guidance=editorial_guidance,
            response_style=response_style,
            requested_style=requested_style or wardrobe_context.user_preferences.requested_style,
            requested_occasion=requested_occasion or wardrobe_context.user_preferences.requested_occasion,
            requested_season=season,
            style_profile_id=profile.id if profile else None,
            style_profile_name=profile.name if profile else None,
            analyzed_items=analyzed_items,
            dominant_colors=colors,
            color_relationship=color_relationship,
            color_strategy=resolved_color_strategy.strategy,
            color_strategy_label=resolved_color_strategy.label,
            color_strategy_reason=resolved_color_strategy.reason,
            color_emphasis=resolved_color_strategy.emphasis,
            silhouette_contrast=silhouette_contrast,
            texture_relationship=texture_relationship,
            statement_pieces=statement_pieces,
            fashion_scores=fashion_scores,
            warnings=warnings,
            explanation_goals=explanation_goals,
            missing_data=missing_data,
            taste=taste_for_prompt(wardrobe_context.user_preference_profile),
        )

    def _resolve_creativity(
        self,
        *,
        explicit_level: int | None,
        user_message: str | None,
    ) -> CreativityLevel:
        creativity, _ = self._creative_request_detector.resolve_creativity_level(
            explicit_level=explicit_level,
            message=user_message,
        )
        return creativity

    @staticmethod
    def _resolve_styling_category(
        *,
        creativity: CreativityLevel,
        color_mode: str,
    ) -> str:
        if color_mode == ColorCompositionMode.AVANT_GARDE:
            return "Avant-Garde"
        if creativity == CreativityLevel.EDITORIAL:
            return "Editorial"
        if creativity == CreativityLevel.BOLD:
            return "Bold"
        if creativity == CreativityLevel.CONSERVATIVE:
            return "Classic"
        return "Elegant"

    @staticmethod
    def _select_items(
        *,
        wardrobe_context: WardrobeContext,
        intent: AdelleIntent,
        focus_item_ids: frozenset[UUID] | None,
    ) -> list[WardrobeItemContext]:
        if focus_item_ids:
            selected = [
                item
                for item in wardrobe_context.wardrobe_items
                if item.id in focus_item_ids
            ]
            if selected:
                return selected[:12]

        pools: list[WardrobeItemContext] = []
        seen: set[UUID] = set()
        for collection in (
            wardrobe_context.favorite_items,
            wardrobe_context.recently_added,
            wardrobe_context.wardrobe_items,
        ):
            for item in collection:
                if item.id in seen:
                    continue
                seen.add(item.id)
                pools.append(item)
                if len(pools) >= 12:
                    return pools
        return pools

    @staticmethod
    def _analyze_item(item: WardrobeItemContext) -> AnalyzedItem:
        tags = normalize_tag_list(item.tags)
        textures = infer_textures(name=item.name, category=item.category, tags=tags)
        silhouette = infer_silhouette(name=item.name, category=item.category, tags=tags)
        return AnalyzedItem(
            id=item.id,
            name=item.name,
            category=item.category,
            color=item.color,
            season=item.season,
            occasion=item.occasion,
            tags=tags,
            inferred_textures=textures,
            inferred_silhouette=silhouette,
            is_statement_candidate=is_statement_candidate(
                name=item.name,
                category=item.category,
                color=item.color,
                tags=tags,
            ),
        )

    @staticmethod
    def _build_explanation_goals(
        *,
        creativity: CreativityLevel,
        styling_category: str,
        color_mode: str,
        color_relationship: str | None,
        color_strategy: str | None = None,
        color_strategy_label: str | None = None,
        silhouette_contrast: str | None,
        texture_relationship: str | None,
        statement_pieces: list[str],
        profile_name: str | None,
    ) -> list[str]:
        goals = [
            "Explain only facts present in this brief.",
            f"Frame the look as {styling_category} styling.",
            f"Use color mode: {color_mode_label(color_mode)}.",
            f"Match the {creativity.label.lower()} creativity level in tone and risk.",
        ]
        if profile_name:
            goals.append(f"Reference the {profile_name} direction without inventing new facts.")
        if color_strategy_label:
            goals.append(
                f"Color strategy for this request: {color_strategy_label}. "
                "Only describe color relationships verified in the selected outfit."
            )
        if color_relationship:
            goals.append(f"Mention the detected color relationship: {color_relationship}.")
        if silhouette_contrast:
            goals.append(f"Describe the silhouette contrast: {silhouette_contrast}.")
        if texture_relationship:
            goals.append(f"Describe the texture relationship: {texture_relationship}.")
        if statement_pieces:
            goals.append(
                "Treat statement piece balance explicitly; supporting items should read quieter."
            )
        if creativity.value >= CreativityLevel.BOLD.value:
            goals.append(
                "If a rule is broken intentionally, explain why the unconventional choice still works."
            )
        if color_mode == ColorCompositionMode.JAPANESE_HARMONY:
            goals.append(
                "Use Japanese-inspired language only when the brief supports layered muted harmony."
            )
        return goals
