"""Unified readiness gating before Adèle produces recommendations."""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator, OutfitReadinessResult
from app.ai.recommendation.outfit_request_state import OutfitRequestState
from app.ai.recommendation.shopping_readiness import ShoppingReadinessEvaluator, ShoppingReadinessResult
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import WardrobeContext


@dataclass(frozen=True)
class RecommendationReadinessResult:
    """Outcome of checking whether a recommendation can proceed."""

    is_ready: bool
    clarification_question: str | None = None
    clarification_field: str | None = None
    missing_fields: tuple[str, ...] = ()
    occasion: str | None = None
    style: str | None = None
    season: str | None = None
    creativity_level: int | None = None
    shopping_goal: str | None = None
    participant_role: str | None = None
    dress_code: str | None = None


class RecommendationReadinessEvaluator:
    """Route readiness checks by intent before generating recommendations."""

    def __init__(
        self,
        *,
        outfit_evaluator: OutfitReadinessEvaluator | None = None,
        shopping_evaluator: ShoppingReadinessEvaluator | None = None,
    ) -> None:
        self._outfit = outfit_evaluator or OutfitReadinessEvaluator()
        self._shopping = shopping_evaluator or ShoppingReadinessEvaluator()

    def evaluate(
        self,
        *,
        intent: AdelleIntent,
        message: str,
        payload: MessageCreateRequest,
        wardrobe_context: WardrobeContext,
        conversation_seed: str = "",
        outfit_state: OutfitRequestState | None = None,
        calendar_hint: object | None = None,
    ) -> RecommendationReadinessResult:
        if intent == AdelleIntent.OUTFIT_RECOMMENDATION:
            return self._from_outfit(
                self._outfit.evaluate(
                    message=message,
                    payload=payload,
                    wardrobe_context=wardrobe_context,
                    conversation_seed=conversation_seed,
                    outfit_state=outfit_state,
                    calendar_hint=calendar_hint,
                )
            )
        if intent == AdelleIntent.SHOPPING_RECOMMENDATION:
            return self._from_shopping(
                self._shopping.evaluate(
                    message=message,
                    payload=payload,
                    wardrobe_context=wardrobe_context,
                    conversation_seed=conversation_seed,
                )
            )
        return RecommendationReadinessResult(is_ready=True)

    @staticmethod
    def _from_outfit(result: OutfitReadinessResult) -> RecommendationReadinessResult:
        clarification_field = result.missing_fields[0] if result.missing_fields else None
        return RecommendationReadinessResult(
            is_ready=result.is_ready,
            clarification_question=result.clarification_question,
            clarification_field=clarification_field,
            missing_fields=result.missing_fields,
            occasion=result.occasion,
            style=result.style,
            season=result.season,
            creativity_level=result.creativity_level,
            participant_role=result.participant_role,
            dress_code=result.dress_code,
        )

    @staticmethod
    def _from_shopping(result: ShoppingReadinessResult) -> RecommendationReadinessResult:
        return RecommendationReadinessResult(
            is_ready=result.is_ready,
            clarification_question=result.clarification_question,
            clarification_field=result.clarification_field,
            missing_fields=result.missing_fields,
            occasion=result.occasion,
            shopping_goal=result.shopping_goal,
        )
