"""Outfit Planner: retrieve → Fashion Brain → deterministic validate → fallback."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from uuid import UUID

from app.ai.providers.exceptions import (
    ProviderNotConfiguredError,
    ProviderResponseError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.ai.providers.fashion import (
    FashionHardConstraints,
    FashionPlan,
    FashionPlanRequest,
    FashionReasoningProvider,
)
from app.ai.providers.fashion_deterministic import DeterministicFashionProvider
from app.ai.recommendation.constraint_validator import validate_fashion_selection
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.candidate_retrieval import CandidatePool
from app.ai.styling.styling_context import StylingContext

logger = logging.getLogger(__name__)

MAX_FASHION_RETRIES = 0
FASHION_PLANNER_VERSION = "v1"


@dataclass(frozen=True)
class OutfitPlanResult:
    candidate: OutfitCandidate | None
    plan: FashionPlan
    validation_reasons: tuple[str, ...]
    used_fallback: bool
    candidate_item_ids: tuple[UUID, ...]


class OutfitPlanner:
    """AI proposes; Assorti grounds and constrains."""

    def __init__(
        self,
        provider: FashionReasoningProvider,
        *,
        fallback_provider: FashionReasoningProvider | None = None,
        max_retries: int = MAX_FASHION_RETRIES,
    ) -> None:
        self._provider = provider
        self._fallback = fallback_provider
        self._max_retries = max_retries

    def plan(
        self,
        *,
        pool: CandidatePool,
        request: FashionPlanRequest,
    ) -> OutfitPlanResult:
        logger.info(
            "[adele-outfit] engine_complete candidates=%s items=%s",
            len(pool.outfits),
            len(pool.items),
        )
        candidate_ids = tuple(item.id for item in pool.items)
        request = request.model_copy(
            update={
                "candidate_items": pool.items,
                "candidate_outfit_ids": [list(outfit.item_ids) for outfit in pool.outfits],
            }
        )
        last_reasons: tuple[str, ...] = ()
        for attempt in range(self._max_retries + 1):
            try:
                plan = self._provider.compose(request)
            except (ProviderTimeoutError, ProviderUnavailableError, ProviderNotConfiguredError, ProviderResponseError):
                logger.warning("[adele-outfit] stage=planner error_type=provider_failed")
                return self._fallback_plan(pool, request, candidate_ids, ("provider_failed",))
            except Exception:
                logger.warning("fashion_provider_unexpected attempt=%s", attempt, exc_info=True)
                return self._fallback_plan(pool, request, candidate_ids, ("provider_failed",))
            validation = validate_fashion_selection(
                plan.selected_item_ids,
                items_by_id=pool.items_by_id,
                allowed_ids=pool.allowed_ids,
                constraints=request.hard_constraints,
            )
            if validation.ok:
                return OutfitPlanResult(
                    candidate=OutfitCandidate(
                        item_ids=tuple(plan.selected_item_ids),
                        score=plan.confidence,
                        rationale_tags=tuple(plan.reasoning_tags),
                    ),
                    plan=plan,
                    validation_reasons=(),
                    used_fallback=plan.used_fallback,
                    candidate_item_ids=candidate_ids,
                )
            last_reasons = validation.reasons
            request = request.model_copy(update={"validation_feedback": list(validation.reasons)})
        return self._fallback_plan(pool, request, candidate_ids, last_reasons)

    def _fallback_plan(
        self,
        pool: CandidatePool,
        request: FashionPlanRequest,
        candidate_ids: tuple[UUID, ...],
        reasons: tuple[str, ...],
    ) -> OutfitPlanResult:
        if self._fallback is None:
            return OutfitPlanResult(
                candidate=None,
                plan=FashionPlan(
                    explanation="Fashion plan rejected by Assorti constraints.",
                    provider=getattr(self._provider, "name", "unknown"),
                    used_fallback=False,
                ),
                validation_reasons=reasons,
                used_fallback=False,
                candidate_item_ids=candidate_ids,
            )
        plan = self._fallback.compose(request)
        plan = plan.model_copy(update={"used_fallback": True})
        validation = validate_fashion_selection(
            plan.selected_item_ids,
            items_by_id=pool.items_by_id,
            allowed_ids=pool.allowed_ids,
            constraints=request.hard_constraints,
        )
        candidate = None
        if validation.ok:
            logger.info("[adele-outfit] validation_ok=true fallback=true")
            candidate = OutfitCandidate(
                item_ids=tuple(plan.selected_item_ids),
                score=plan.confidence,
                rationale_tags=tuple(plan.reasoning_tags),
            )
        elif pool.outfits:
            first = pool.outfits[0]
            ranked_validation = validate_fashion_selection(
                list(first.item_ids),
                items_by_id=pool.items_by_id,
                allowed_ids=pool.allowed_ids,
                constraints=request.hard_constraints,
            )
            if ranked_validation.ok:
                logger.info("[adele-outfit] validation_ok=true fallback=ranked_first_validated")
                candidate = first
                plan = plan.model_copy(update={"selected_item_ids": list(first.item_ids), "used_fallback": True})
                validation = ranked_validation
            else:
                logger.info(
                    "[adele-outfit] validation_ok=false fallback=ranked_first reasons=%s",
                    ranked_validation.reasons,
                )
        return OutfitPlanResult(
            candidate=candidate,
            plan=plan,
            validation_reasons=validation.reasons if not validation.ok else reasons,
            used_fallback=True,
            candidate_item_ids=candidate_ids,
        )


def build_plan_request(
    *,
    styling: StylingContext,
    constraints: FashionHardConstraints,
    personal,
    user_intent: str,
    response_language: str = "he",
) -> FashionPlanRequest:
    return FashionPlanRequest(
        styling_context=styling,
        hard_constraints=constraints,
        personal_context=personal,
        user_intent=user_intent,
        response_language=response_language if response_language in {"he", "en"} else "he",
    )


def default_fallback_provider() -> DeterministicFashionProvider:
    return DeterministicFashionProvider()
