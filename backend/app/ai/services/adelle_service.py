"""Adèle message orchestration service."""

from __future__ import annotations

import json
import logging
import time
import types
from collections.abc import Generator, Iterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from app.ai.cancellation import (
    RequestCancelledError,
    begin_request,
    checkpoint,
    end_request,
)
from app.ai.fashion_intelligence.engine import OutfitFashionIntelligenceEngine
from app.ai.fashion_reasoning.agent import AdeleFashionReasoningAgent
from app.ai.fashion_reasoning.candidate_builder import build_candidate_briefs
from app.ai.fashion_reasoning.schemas import FashionReasoningRequest, FashionReasoningResult
from app.ai.gateway.base import LLMCompletionRequest, LLMGateway, LLMMessage
from app.ai.gateway.exceptions import LLMCancelledError
from app.ai.intelligence.engine import FashionIntelligenceEngine
from app.ai.prompts.examples.library import FewShotExampleSelector
from app.ai.prompts.registry import PromptRegistry
from app.ai.rag.retriever import KnowledgeRetriever
from app.ai.rag.schemas import RetrievalResult
from app.ai.rag.skip import should_skip_rag_retrieval
from app.ai.streaming import extract_assistant_message_prefix
from app.ai.recommendation.engine import OutfitCandidate, OutfitCandidateEngine
from app.ai.recommendation.renderable_outfit_resolver import RenderableOutfitResolver
from app.ai.recommendation.recommendation_readiness import RecommendationReadinessEvaluator
from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.recommendation.outfit_request_state import (
    OutfitRequestStateMachine,
    conversation_history_entry_from_message,
)
from app.ai.recommendation.pending_outfit_request import should_continue_outfit_building
from app.ai.recommendation.pending_shopping_request import should_continue_shopping_recommendation
from app.ai.persona.conversation_context import ConversationContextAnalyzer
from app.ai.persona.expressions import (
    first_name_from_display_name,
    incomplete_outfit_message,
    personalize_with_name,
    pick_phrase,
    INSUFFICIENT_WARDROBE_RESPONSES,
)
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.message import MessageCreateRequest, MessageResponse, SendMessageResponse
from app.ai.streaming import AdelleStreamEvent
from app.ai.schemas.structured_response import AdelleStructuredResponse, OutfitEngineDiagnosticsDetail
from app.ai.schemas.wardrobe_context import (
    ContextRequestOptions,
    WardrobeContext,
    WardrobeContextRequest,
    WardrobeItemContext,
)
from app.ai.security.prompt_safety import SAFE_REFUSAL_MESSAGE, is_prompt_injection_attempt
from app.ai.services.intent_detector import IntentDetector, build_intent_detection_request
from app.ai.services.prompt_builder import PromptBuilder, PromptBuildInput
from app.ai.services.prompt_token_metrics import (
    log_prompt_token_breakdown,
    measure_prompt_tokens,
)
from app.ai.services.caption_grounding import (
    build_grounded_fallback_caption,
    build_grounding_retry_instruction,
)
from app.ai.services.hebrew_outfit_caption import (
    build_outfit_caption,
    should_replace_outfit_caption,
)
from app.ai.services.outfit_recommendation_validator import (
    OutfitRecommendationFailureReason,
    validate_outfit_recommendation,
)
from app.ai.services.response_validator import ResponseValidator, ValidationContext, ValidationResult
from app.ai.services.pipeline_timing import PipelineTimingTracker
from app.ai.services.wardrobe_context_builder import WardrobeContextBuilder
from app.ai.wardrobe_index.provider import OutfitWardrobeProvider
from app.core.exceptions import ConversationNotFoundError, InvalidTokenError
from app.ai.cache.account_erasure import require_snapshot_access
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository

logger = logging.getLogger(__name__)

_MAX_CAPTION_GROUNDING_RETRIES = 2


def infer_response_locale(payload: MessageCreateRequest) -> str | None:
    """Resolve a new turn using the product-enforced request locale."""
    from app.ai.services.response_language import resolve_response_language

    return resolve_response_language(
        content=payload.content,
        ui_locale=payload.locale,
    ).resolved_response_language


def _stored_no_heels(user: User, conversation: object | None) -> bool:
    """Hard no-heels from profile or this conversation's session."""
    prefs = user.style_preferences or {}
    hard = prefs.get("hard_constraints") if isinstance(prefs, dict) else None
    if isinstance(hard, dict) and hard.get("no_heels"):
        return True
    session_state = getattr(conversation, "session_state", None)
    if isinstance(session_state, dict):
        session_hard = session_state.get("hard_constraints")
        if isinstance(session_hard, dict) and session_hard.get("no_heels"):
            return True
    return False


def _explicit_no_heels_for_message(message: str) -> bool:
    from app.ai.recommendation.user_outfit_constraints import explicitly_requests_no_heels

    return explicitly_requests_no_heels(message)


@dataclass(frozen=True)
class AdelleServiceConfig:
    """Runtime configuration for AdelleService."""

    temperature: float
    max_conversation_messages: int
    model_name: str
    rag_top_k: int = 5
    rag_top_k_outfit: int = 2
    max_output_tokens: int = 384
    fashion_reasoning_llm_final_pass: bool = False
    fashion_reasoning_top_k: int = 4



def _taste_for_caption(wardrobe_context: object) -> dict[str, list[str] | str] | None:
    """Short taste digest for captions. No ids, no raw chat."""
    from app.ai.providers.personal_brain import taste_for_prompt

    profile = getattr(wardrobe_context, "user_preference_profile", None)
    return taste_for_prompt(profile)


class AdelleService:
    """Orchestrates Adèle's end-to-end AI message pipeline."""

    def __init__(
        self,
        *,
        conversation_repository: ConversationRepository,
        intent_detector: IntentDetector,
        wardrobe_context_builder: WardrobeContextBuilder,
        knowledge_retriever: KnowledgeRetriever,
        prompt_builder: PromptBuilder,
        response_validator: ResponseValidator,
        response_enricher: ResponseEnricher,
        llm_gateway: LLMGateway,
        prompt_registry: PromptRegistry,
        config: AdelleServiceConfig,
        fashion_intelligence_engine: FashionIntelligenceEngine,
        outfit_candidate_engine: OutfitCandidateEngine | None = None,
        outfit_fashion_intelligence_engine: OutfitFashionIntelligenceEngine | None = None,
        fashion_reasoning_agent: AdeleFashionReasoningAgent | None = None,
        outfit_wardrobe_provider: OutfitWardrobeProvider | None = None,
        renderable_outfit_resolver: RenderableOutfitResolver | None = None,
        outfit_readiness_evaluator: OutfitReadinessEvaluator | None = None,
        recommendation_readiness_evaluator: RecommendationReadinessEvaluator | None = None,
        few_shot_selector: FewShotExampleSelector | None = None,
        outfit_service: object | None = None,
        calendar_event_service: object | None = None,
        outfit_planner: object | None = None,
    ) -> None:
        self._conversation_repository = conversation_repository
        self._intent_detector = intent_detector
        self._wardrobe_context_builder = wardrobe_context_builder
        self._knowledge_retriever = knowledge_retriever
        self._prompt_builder = prompt_builder
        self._response_validator = response_validator
        self._response_enricher = response_enricher
        self._llm_gateway = llm_gateway
        self._prompt_registry = prompt_registry
        self._config = config
        self._outfit_candidate_engine = outfit_candidate_engine
        self._outfit_fashion_intelligence_engine = outfit_fashion_intelligence_engine
        self._fashion_reasoning_agent = fashion_reasoning_agent
        self._outfit_wardrobe_provider = outfit_wardrobe_provider
        self._renderable_outfit_resolver = renderable_outfit_resolver or RenderableOutfitResolver()
        self._recommendation_readiness_evaluator = recommendation_readiness_evaluator or RecommendationReadinessEvaluator(
            outfit_evaluator=outfit_readiness_evaluator,
        )
        self._conversation_analyzer = ConversationContextAnalyzer()
        self._fashion_intelligence_engine = fashion_intelligence_engine
        self._few_shot_selector = few_shot_selector or FewShotExampleSelector()
        self._outfit_service = outfit_service
        self._calendar_event_service = calendar_event_service
        self._outfit_planner = outfit_planner

    def send_message(
        self,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
    ) -> SendMessageResponse:
        """Process a user message and return Adèle's structured response."""
        require_snapshot_access(user.id)
        started_at = time.perf_counter()
        if hasattr(self._llm_gateway, "last_call"):
            self._llm_gateway.last_call = None
        conversation = self._conversation_repository.get_by_id_and_user(
            conversation_id,
            user.id,
        )
        if conversation is None:
            raise ConversationNotFoundError()

        from app.ai.recommendation.outfit_retry import apply_session_retry_to_payload

        payload = apply_session_retry_to_payload(payload, conversation.session_state)

        try:
            result = self._consume_pipeline_result(
                self._send_message_orchestration(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                )
            )
            require_snapshot_access(user.id)
            return result
        except (ConversationNotFoundError, InvalidTokenError):
            raise
        except Exception as exc:
            return self._handle_graceful_failure(
                user=user,
                conversation_id=conversation_id,
                payload=payload,
                started_at=started_at,
                exc=exc,
            )

    def stream_message(
        self,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
    ) -> Iterator[AdelleStreamEvent]:
        """Yield Ollama token events, then the persisted SendMessageResponse."""
        require_snapshot_access(user.id)
        started_at = time.perf_counter()
        conversation = self._conversation_repository.get_by_id_and_user(
            conversation_id,
            user.id,
        )
        if conversation is None:
            raise ConversationNotFoundError()

        from app.ai.recommendation.outfit_retry import apply_session_retry_to_payload

        payload = apply_session_retry_to_payload(payload, conversation.session_state)
        cancellation = begin_request(conversation_id, payload.request_id)
        pipeline = None
        try:
            yield AdelleStreamEvent(kind="status", text="composing", request_id=cancellation.request_id)
            pipeline = self._send_message_orchestration(
                user=user,
                conversation_id=conversation_id,
                payload=payload,
                started_at=started_at,
            )
            if isinstance(pipeline, SendMessageResponse):
                yield AdelleStreamEvent(
                    kind="done",
                    response=pipeline,
                    request_id=cancellation.request_id,
                )
            else:
                try:
                    while True:
                        checkpoint("streaming_tokens")
                        chunk = next(pipeline)
                        if isinstance(chunk, str) and chunk:
                            yield AdelleStreamEvent(
                                kind="token",
                                text=chunk,
                                request_id=cancellation.request_id,
                            )
                except StopIteration as stop:
                    response = stop.value
                    if not isinstance(response, SendMessageResponse):
                        raise RuntimeError("Adèle pipeline produced no response.") from None
                    if cancellation.is_cancelled():
                        yield AdelleStreamEvent(
                            kind="cancelled",
                            text=str(cancellation.stage),
                            request_id=cancellation.request_id,
                        )
                    else:
                        yield AdelleStreamEvent(
                            kind="done",
                            response=response,
                            request_id=cancellation.request_id,
                        )
        except ConversationNotFoundError:
            raise
        except (RequestCancelledError, LLMCancelledError) as exc:
            stage = getattr(exc, "stage", cancellation.stage)
            elapsed_ms = int((time.perf_counter() - started_at) * 1000)
            logger.info(
                "adelle_request_cancelled request_id=%s conversation_id=%s stage=%s elapsed_ms=%d",
                cancellation.request_id,
                conversation_id,
                stage,
                elapsed_ms,
            )
            yield AdelleStreamEvent(
                kind="cancelled",
                text=str(stage),
                request_id=cancellation.request_id,
            )
        except Exception as exc:
            if cancellation.is_cancelled():
                logger.info(
                    "adelle_request_cancelled request_id=%s conversation_id=%s stage=%s swallowed_error=%s",
                    cancellation.request_id,
                    conversation_id,
                    cancellation.stage,
                    type(exc).__name__,
                )
                yield AdelleStreamEvent(
                    kind="cancelled",
                    text=str(cancellation.stage),
                    request_id=cancellation.request_id,
                )
            else:
                yield AdelleStreamEvent(
                    kind="done",
                    response=self._handle_graceful_failure(
                        user=user,
                        conversation_id=conversation_id,
                        payload=payload,
                        started_at=started_at,
                        exc=exc,
                    ),
                    request_id=cancellation.request_id,
                )
        finally:
            try:
                close = getattr(pipeline, "close", None)
                if close is not None:
                    close()
            finally:
                end_request(cancellation)

    @staticmethod
    def _consume_pipeline_result(pipeline: object) -> SendMessageResponse:
        """Drain token yields and return the generator's SendMessageResponse."""
        if isinstance(pipeline, SendMessageResponse):
            return pipeline
        try:
            while True:
                next(pipeline)  # type: ignore[arg-type]
        except StopIteration as stop:
            response = stop.value
            if not isinstance(response, SendMessageResponse):
                raise RuntimeError("Adèle pipeline produced no response.") from None
            return response

    def _send_message_orchestration(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
    ) -> Generator[str, None, SendMessageResponse]:
        """Run the full Adèle message pipeline (yields LLM tokens; returns response)."""
        from app.ai.generation_once import (
            acquire_generation,
            bind_current_claim,
            wait_for_generation,
        )
        from app.ai.schemas.message import SendMessageResponse as PipelineResponse

        claim = acquire_generation(conversation_id, payload.request_id)
        bind_current_claim(claim)
        if not claim.owner:
            waited = wait_for_generation(claim)
            if isinstance(waited, PipelineResponse):
                logger.info(
                    "adelle_generation_replay request_id=%s conversation_id=%s "
                    "generation_execution_id=%s",
                    payload.request_id,
                    conversation_id,
                    claim.slot.execution_id,
                )
                return waited
            logger.warning(
                "adelle_generation_duplicate_timeout request_id=%s conversation_id=%s "
                "generation_execution_id=%s",
                payload.request_id,
                conversation_id,
                claim.slot.execution_id,
            )
            return self._handle_graceful_failure(
                user=user,
                conversation_id=conversation_id,
                payload=payload,
                started_at=started_at,
                exc=RuntimeError("duplicate_generation_timeout"),
                persist=False,
            )

        timing = PipelineTimingTracker(conversation_id)
        checkpoint("pipeline_start")
        persist_no_heels = False
        if is_prompt_injection_attempt(payload.content):
            timing.mark("prompt_injection_detected")
            return self._finish_pipeline_response(
                self._handle_prompt_injection(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                ),
                timing,
            )

        conversation = self._conversation_repository.get_by_id_and_user(
            conversation_id,
            user.id,
        )
        recent_messages = self._conversation_repository.list_recent_messages_by_conversation_and_user(
            conversation_id,
            user.id,
            limit=self._config.max_conversation_messages,
        )
        early_history = [
            conversation_history_entry_from_message(message)
            for message in recent_messages
        ]
        from app.ai.persona.conversational_responses import (
            conversational_response_for_message,
            is_conversational_closure_message,
        )

        has_active_outfit = bool(
            conversation is not None
            and isinstance(conversation.session_state, dict)
            and conversation.session_state.get("active_outfit")
        )
        if is_conversational_closure_message(
            payload.content,
            history=early_history,
            has_active_outfit=has_active_outfit,
        ):
            timing.mark("conversational_closure")
            return self._finish_pipeline_response(
                self._handle_conversational_closure(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                ),
                timing,
            )

        from app.ai.persona.identity_knowledge import resolve_personal_question

        personal_history = early_history
        personal_match = resolve_personal_question(
            payload.content,
            history=personal_history,
            variation_seed=str(conversation_id),
        )
        if personal_match is not None:
            timing.mark("personal_question_resolved")
            return self._finish_pipeline_response(
                self._handle_personal_question(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    match=personal_match,
                ),
                timing,
            )

        intent_result = self._intent_detector.detect(
            build_intent_detection_request(
                message=payload.content,
                explicit_intent=payload.explicit_intent,
                item_metadata=payload.item_evaluation_metadata,
            )
        )

        from app.ai.recommendation.outfit_retry import SESSION_KEY, is_outfit_retry_message
        from app.ai.schemas.intent_detection import IntentDetectionResult

        if (
            conversation is not None
            and is_outfit_retry_message(payload.content)
            and isinstance(conversation.session_state, dict)
            and conversation.session_state.get(SESSION_KEY, {}).get("ready_to_generate")
        ):
            intent_result = IntentDetectionResult(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                source="outfit_retry",
            )

        timing.mark("intent_detected")
        checkpoint("intent_routing")
        from app.ai.services.response_language import resolve_response_language

        language_resolution = resolve_response_language(
            content=payload.content,
            ui_locale=payload.locale,
        )
        self._last_language_resolution = language_resolution
        logger.info(
            "adelle_routing conversation_id=%s request_id=%s detected_intent=%s intent_source=%s "
            "response_language=%s ui_locale=%s detected_message_language=%s "
            "conversation_language=%s composer_language=%s rag_used=%s",
            conversation_id,
            payload.request_id,
            intent_result.intent.value,
            intent_result.source,
            language_resolution.resolved_response_language,
            language_resolution.ui_locale,
            language_resolution.detected_message_language,
            language_resolution.conversation_language,
            language_resolution.composer_language,
            "pending",
        )

        context_request = WardrobeContextRequest(
            authenticated_user_id=user.id,
            intent=intent_result.intent,
            requested_style=payload.requested_style,
            requested_occasion=payload.requested_occasion,
            requested_season=payload.requested_season,
            creativity_level=payload.creativity_level,
            item_evaluation_metadata=payload.item_evaluation_metadata,
            conversation_id=conversation_id,
            user_message=payload.content,
            locale=language_resolution.resolved_response_language,
            options=ContextRequestOptions(
                max_conversation_messages=self._config.max_conversation_messages,
            ),
        )
        wardrobe_context = self._wardrobe_context_builder.build(context_request)
        timing.mark("wardrobe_context_built")
        payload = self._filter_unowned_must_include(payload, wardrobe_context, user_id=user.id)

        if self._is_wardrobe_color_advice_request(payload.content, intent_result.intent):
            timing.mark("wardrobe_color_advice_routed")
            return self._finish_pipeline_response(
                self._handle_wardrobe_color_advice(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    intent_result=intent_result,
                    wardrobe_context=wardrobe_context,
                    user_first_name=first_name_from_display_name(user.display_name),
                ),
                timing,
            )

        from app.ai.recommendation.active_outfit_state import (
            clear_active_outfit,
            restore_active_outfit,
        )
        from app.ai.recommendation.outfit_follow_up import FollowUpKind, classify_outfit_follow_up

        restore_wardrobe_items = list(wardrobe_context.wardrobe_items)
        if self._outfit_wardrobe_provider is not None:
            restore_wardrobe_items = self._outfit_wardrobe_provider.get_index(user.id).all_items()
        active_outfit = restore_active_outfit(
            session_state=conversation.session_state if conversation is not None else None,
            history=wardrobe_context.conversation_history,
            wardrobe_items=restore_wardrobe_items,
        )
        outfit_follow_up = classify_outfit_follow_up(
            payload.content,
            active_outfit=active_outfit,
            history=wardrobe_context.conversation_history,
            wardrobe_items=restore_wardrobe_items,
        )
        timing.mark("active_outfit_evaluated")

        if outfit_follow_up.kind == FollowUpKind.AMBIGUOUS:
            timing.mark("active_outfit_clarification_required")
            from app.ai.services.intent_detector import IntentDetectionResult

            return self._finish_pipeline_response(
                self._handle_clarification(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    intent_result=IntentDetectionResult(
                        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                        source="active_outfit_ambiguous",
                    ),
                    intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                    question=outfit_follow_up.clarification_question
                    or (
                        "האם ממשיכות עם הלוק הנוכחי, או לוק חדש לגמרי?"
                        if infer_response_locale(payload) == "he"
                        else "Are we finishing the current look, or would you like a completely new outfit?"
                    ),
                    clarification_field="active_outfit_intent",
                ),
                timing,
            )

        if outfit_follow_up.kind == FollowUpKind.NEW_OUTFIT and conversation is not None:
            cleared_state = clear_active_outfit(conversation.session_state)
            if cleared_state != conversation.session_state:
                self._conversation_repository.update_session_state(conversation, cleared_state or {})
            active_outfit = None
            timing.mark("active_outfit_cleared")

        if (
            outfit_follow_up.kind in {FollowUpKind.COMPLETE_SLOT, FollowUpKind.REPLACE_SLOT}
            and outfit_follow_up.completion_request is not None
        ):
            if active_outfit is None or not active_outfit.selected_items:
                from app.ai.recommendation.active_outfit_state import build_active_outfit_from_items
                from app.ai.recommendation.outfit_refinement import last_generated_outfit_item_ids

                history_ids = last_generated_outfit_item_ids(wardrobe_context.conversation_history)
                if history_ids:
                    active_outfit = build_active_outfit_from_items(
                        history_ids,
                        items_by_id={item.id: item for item in restore_wardrobe_items},
                    )
            if active_outfit is not None:
                timing.mark("active_outfit_slot_follow_up")
                return self._finish_pipeline_response(
                    self._handle_outfit_slot_completion(
                        user=user,
                        conversation_id=conversation_id,
                        payload=payload,
                        started_at=started_at,
                        active_outfit=active_outfit,
                        completion_request=outfit_follow_up.completion_request,
                        wardrobe_context=wardrobe_context,
                        timing=timing,
                    ),
                    timing,
                )

        if outfit_follow_up.kind == FollowUpKind.STYLE_ADJUST and active_outfit is not None:
            timing.mark("active_outfit_style_adjustment")
            return self._finish_pipeline_response(
                self._handle_active_outfit_style_adjustment(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    active_outfit=active_outfit,
                    wardrobe_context=wardrobe_context,
                    conversation=conversation,
                ),
                timing,
            )

        if outfit_follow_up.kind == FollowUpKind.SAVE_OUTFIT and active_outfit is not None:
            timing.mark("active_outfit_save_requested")
            return self._finish_pipeline_response(
                self._handle_save_active_outfit(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    active_outfit=active_outfit,
                    wardrobe_context=wardrobe_context,
                ),
                timing,
            )

        from app.ai.recommendation.outfit_refinement import parse_outfit_refinement

        outfit_refinement = parse_outfit_refinement(
            payload.content,
            history=wardrobe_context.conversation_history,
            wardrobe_items=restore_wardrobe_items,
            fallback_item_ids=tuple(active_outfit.item_ids) if active_outfit is not None else None,
        )
        if outfit_refinement is not None:
            from app.ai.schemas.intent_detection import IntentDetectionResult

            intent_result = IntentDetectionResult(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                source="outfit_refinement",
            )
            context_updates: dict[str, object] = {"intent": intent_result.intent}
            if outfit_refinement.requested_season:
                context_updates["requested_season"] = outfit_refinement.requested_season
            context_request = context_request.model_copy(update=context_updates)
            wardrobe_context = self._wardrobe_context_builder.build(context_request)
            timing.mark("outfit_refinement_context_rebuilt")
        elif outfit_follow_up.kind in {FollowUpKind.REPLACE_SLOT, FollowUpKind.STYLE_ADJUST}:
            from app.ai.schemas.intent_detection import IntentDetectionResult

            intent_result = IntentDetectionResult(
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                source="active_outfit_follow_up",
            )

        if outfit_follow_up.kind == FollowUpKind.NONE and outfit_refinement is None:
            grounded_style = self._maybe_grounded_style_response(
                user=user,
                conversation_id=conversation_id,
                payload=payload,
                started_at=started_at,
                intent_result=intent_result,
                wardrobe_context=wardrobe_context,
                conversation=conversation,
            )
            if grounded_style is not None:
                timing.mark("style_knowledge_answered")
                return self._finish_pipeline_response(grounded_style, timing)

        if intent_result.intent != AdelleIntent.OUTFIT_RECOMMENDATION:
            recent_messages = self._conversation_repository.list_recent_messages_by_conversation_and_user(
                conversation_id,
                user.id,
                limit=self._config.max_conversation_messages,
            )
            conversation_history = [
                conversation_history_entry_from_message(message)
                for message in recent_messages
            ]
            if should_continue_outfit_building(
                message=payload.content,
                history=conversation_history,
            ):
                from app.ai.schemas.intent_detection import IntentDetectionResult

                intent_result = IntentDetectionResult(
                    intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                    source="pending_outfit_context",
                )
                context_request = context_request.model_copy(update={"intent": intent_result.intent})
                wardrobe_context = self._wardrobe_context_builder.build(context_request)
                timing.mark("pending_outfit_context_rebuilt")
            elif should_continue_shopping_recommendation(
                message=payload.content,
                history=conversation_history,
            ):
                from app.ai.schemas.intent_detection import IntentDetectionResult

                intent_result = IntentDetectionResult(
                    intent=AdelleIntent.SHOPPING_RECOMMENDATION,
                    source="pending_shopping_context",
                )
                context_request = context_request.model_copy(update={"intent": intent_result.intent})
                wardrobe_context = self._wardrobe_context_builder.build(context_request)
                timing.mark("pending_shopping_context_rebuilt")

        from app.ai.recommendation.shopping_intent_patterns import is_general_wardrobe_shopping_request

        if (
            intent_result.intent == AdelleIntent.SHOPPING_RECOMMENDATION
            and is_general_wardrobe_shopping_request(payload.content)
        ):
            timing.mark("wardrobe_shopping_advice_routed")
            return self._finish_pipeline_response(
                self._handle_wardrobe_shopping_advice(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    intent_result=intent_result,
                    wardrobe_context=wardrobe_context,
                    user_first_name=first_name_from_display_name(user.display_name),
                ),
                timing,
            )

        if intent_result.intent == AdelleIntent.WARDROBE_ANALYSIS:
            timing.mark("wardrobe_analysis_routed")
            return self._finish_pipeline_response(
                self._handle_wardrobe_analysis(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    intent_result=intent_result,
                    wardrobe_context=wardrobe_context,
                    user_first_name=first_name_from_display_name(user.display_name),
                ),
                timing,
            )

        if intent_result.intent == AdelleIntent.ITEM_EVALUATION:
            from app.ai.recommendation.item_evaluation_intent_patterns import (
                has_item_evaluation_input,
            )

            if not has_item_evaluation_input(payload.item_evaluation_metadata):
                from app.ai.persona.expressions import clarification_for

                timing.mark("item_evaluation_details_required")
                return self._finish_pipeline_response(
                    self._handle_clarification(
                        user=user,
                        conversation_id=conversation_id,
                        payload=payload,
                        started_at=started_at,
                        intent_result=intent_result,
                        intent=AdelleIntent.ITEM_EVALUATION,
                        question=clarification_for("item_details", str(conversation_id)),
                        clarification_field="item_details",
                        user_first_name=first_name_from_display_name(user.display_name),
                    ),
                    timing,
                )
            timing.mark("item_evaluation_compatibility_routed")
            return self._finish_pipeline_response(
                self._handle_wardrobe_item_compatibility(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    intent_result=intent_result,
                    wardrobe_context=wardrobe_context,
                    user_first_name=first_name_from_display_name(user.display_name),
                ),
                timing,
            )

        user_first_name = first_name_from_display_name(user.display_name)
        conversation_context = self._conversation_analyzer.analyze(
            message=payload.content,
            history=wardrobe_context.conversation_history,
        )
        from app.ai.persona.conversation_style_memory import analyze_conversation_style_memory

        style_memory = analyze_conversation_style_memory(
            wardrobe_context.conversation_history,
            items_by_id={item.id: item for item in wardrobe_context.wardrobe_items},
        )
        timing.mark("conversation_context_analyzed")

        resolved_occasion = payload.requested_occasion
        resolved_style = payload.requested_style
        resolved_season = payload.requested_season
        resolved_creativity = payload.creativity_level
        resolved_participant_role: str | None = None
        resolved_dress_code: str | None = None
        calendar_hint = None
        if intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION:
            calendar_hint = self._resolve_calendar_styling_hint(
                user,
                payload.content,
                wardrobe_context=wardrobe_context,
            )

        outfit_state = None
        if intent_result.intent in {
            AdelleIntent.OUTFIT_RECOMMENDATION,
            AdelleIntent.SHOPPING_RECOMMENDATION,
        }:
            if intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION:
                outfit_state = OutfitRequestStateMachine.apply_current_message(
                    OutfitRequestStateMachine.build_from_history(wardrobe_context.conversation_history),
                    payload.content,
                )
                conversation = self._conversation_repository.get_by_id_and_user(
                    conversation_id,
                    user.id,
                )
                if conversation is not None:
                    from app.ai.recommendation.outfit_retry import merge_outfit_state_with_session

                    outfit_state = merge_outfit_state_with_session(
                        outfit_state,
                        conversation.session_state,
                    )
            readiness = self._recommendation_readiness_evaluator.evaluate(
                intent=intent_result.intent,
                message=payload.content,
                payload=payload,
                wardrobe_context=wardrobe_context,
                conversation_seed=str(conversation_id),
                outfit_state=outfit_state if intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION else None,
                calendar_hint=calendar_hint if intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION else None,
            )
            if outfit_refinement is not None:
                from dataclasses import replace

                readiness = replace(readiness, is_ready=True)
            if not readiness.is_ready:
                timing.mark("readiness_clarification_required")
                if intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION and outfit_state is not None:
                    self._persist_outfit_consultation(
                        conversation_id=conversation_id,
                        user=user,
                        outfit_state=outfit_state,
                        pending_field=readiness.clarification_field,
                    )
                return self._finish_pipeline_response(
                    self._handle_clarification(
                        user=user,
                        conversation_id=conversation_id,
                        payload=payload,
                        started_at=started_at,
                        intent_result=intent_result,
                        intent=intent_result.intent,
                        question=readiness.clarification_question or "What are we dressing for?",
                        clarification_field=readiness.clarification_field,
                        user_first_name=user_first_name,
                    ),
                    timing,
                )
            if intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION:
                resolved_occasion = readiness.occasion or resolved_occasion
                resolved_style = readiness.style or resolved_style
                resolved_season = readiness.season or resolved_season
                if outfit_refinement is not None and outfit_refinement.requested_season:
                    resolved_season = outfit_refinement.requested_season
                resolved_creativity = readiness.creativity_level or resolved_creativity
                resolved_participant_role = getattr(readiness, "participant_role", None)
                resolved_dress_code = getattr(readiness, "dress_code", None)
                if calendar_hint is not None:
                    resolved_occasion = resolved_occasion or calendar_hint.occasion
                    resolved_dress_code = resolved_dress_code or calendar_hint.dress_code
                if outfit_state is not None:
                    resolved_participant_role = (
                        resolved_participant_role or outfit_state.participant_role
                    )
                    resolved_dress_code = resolved_dress_code or outfit_state.dress_code
                    from app.ai.recommendation.occasion_context import log_outfit_request_state

                    log_outfit_request_state(
                        conversation_id=conversation_id,
                        source="before_outfit_generation",
                        occasion=resolved_occasion,
                        participant_role=resolved_participant_role,
                        dress_code=resolved_dress_code,
                        style=resolved_style,
                        season=resolved_season,
                        creativity_level=resolved_creativity,
                        footwear_preference=outfit_state.footwear_preference,
                        constraints=outfit_state.constraints,
                        pending_field=outfit_state.pending_field,
                        active=outfit_state.active,
                    )
                    if readiness.is_ready and outfit_state.active:
                        self._persist_outfit_consultation(
                            conversation_id=conversation_id,
                            user=user,
                            outfit_state=outfit_state,
                            pending_field=None,
                        )
                    if readiness.is_ready and resolved_participant_role == "bride":
                        bridal_gap = self._evaluate_bridal_wardrobe_gap(
                            user_id=user.id,
                            participant_role=resolved_participant_role,
                            dress_code=resolved_dress_code,
                            wardrobe_context=wardrobe_context,
                        )
                        if bridal_gap is not None:
                            timing.mark("bridal_wardrobe_gap")
                            return self._finish_pipeline_response(
                                self._handle_bridal_wardrobe_gap(
                                    user=user,
                                    conversation_id=conversation_id,
                                    payload=payload,
                                    started_at=started_at,
                                    message=bridal_gap,
                                ),
                                timing,
                            )
            timing.mark("readiness_evaluated")

        from app.ai.style_knowledge.style_detection import resolve_style_from_conversation

        detected_style = resolve_style_from_conversation(
            payload.content,
            history=wardrobe_context.conversation_history,
            persisted_style=active_outfit.style if active_outfit is not None else None,
        )
        if detected_style:
            resolved_style = detected_style
        elif resolved_style is None and outfit_state is not None and outfit_state.style:
            resolved_style = outfit_state.style
        if resolved_style:
            timing.mark("style_profile_resolved")

        stylist_brief = self._fashion_intelligence_engine.build_brief(
            wardrobe_context=wardrobe_context,
            intent=intent_result.intent,
            user_message=payload.content,
            requested_style=resolved_style,
            requested_occasion=resolved_occasion,
            requested_season=resolved_season,
            creativity_level=resolved_creativity,
        )
        from app.ai.recommendation.user_outfit_constraints import (
            merge_constraints_from_history,
            parse_user_outfit_constraints,
        )

        parsed_constraints = merge_constraints_from_history(
            parse_user_outfit_constraints(
                payload.content,
                wardrobe_items=list(wardrobe_context.wardrobe_items),
                history=wardrobe_context.conversation_history,
                extra_required_item_ids=tuple(payload.must_include_item_ids),
                extra_no_heels=_explicit_no_heels_for_message(payload.content),
            ),
            history=wardrobe_context.conversation_history,
            wardrobe_items=list(wardrobe_context.wardrobe_items),
        )
        if parsed_constraints.requested_colors:
            color_label = ", ".join(parsed_constraints.requested_colors)
            stylist_brief = stylist_brief.model_copy(
                update={
                    "requested_colors": list(parsed_constraints.requested_colors),
                    "color_emphasis": max(stylist_brief.color_emphasis, 0.78),
                    "editorial_guidance": [
                        *stylist_brief.editorial_guidance,
                        (
                            f"The user explicitly requested {color_label}. "
                            "The selected outfit must reflect that request in your explanation."
                        ),
                    ],
                }
            )
        if conversation_context.editorial_hints:
            stylist_brief = stylist_brief.model_copy(
                update={
                    "editorial_guidance": [
                        *stylist_brief.editorial_guidance,
                        *conversation_context.editorial_hints,
                    ],
                }
            )
        if style_memory.editorial_observations:
            stylist_brief = stylist_brief.model_copy(
                update={
                    "editorial_guidance": [
                        *stylist_brief.editorial_guidance,
                        *(
                            f"Observed preference (only mention when relevant): {observation}"
                            for observation in style_memory.editorial_observations
                        ),
                    ],
                }
            )
        if resolved_participant_role == "bride":
            stylist_brief = stylist_brief.model_copy(
                update={
                    "editorial_guidance": [
                        *stylist_brief.editorial_guidance,
                        (
                            "The user is the bride. Prioritize bridal ceremony attire from the wardrobe. "
                            "Do not substitute guest or casual looks unless no bridal options exist."
                        ),
                    ],
                }
            )
        if user_first_name:
            stylist_brief = stylist_brief.model_copy(
                update={
                    "response_style": [
                        *stylist_brief.response_style,
                        f"user_first_name:{user_first_name}",
                    ],
                }
            )
        if calendar_hint is not None:
            calendar_guidance = (
                wardrobe_context.scheduled_events_prompt()
                if wardrobe_context.scheduled_events
                else calendar_hint.editorial_note()
            )
            stylist_brief = stylist_brief.model_copy(
                update={
                    "editorial_guidance": [
                        *stylist_brief.editorial_guidance,
                        calendar_guidance,
                    ],
                    "requested_occasion": stylist_brief.requested_occasion or calendar_hint.occasion,
                }
            )
        elif wardrobe_context.scheduled_events:
            stylist_brief = stylist_brief.model_copy(
                update={
                    "editorial_guidance": [
                        *stylist_brief.editorial_guidance,
                        wardrobe_context.scheduled_events_prompt(),
                    ],
                    "requested_occasion": (
                        stylist_brief.requested_occasion
                        or wardrobe_context.calendar_event.occasion
                    ),
                }
            )
        if outfit_refinement is not None:
            refinement_updates: dict[str, object] = {}
            if outfit_refinement.target_slots:
                slot_label = outfit_refinement.target_slots[0].replace("_", " ")
                context_note = ""
                if outfit_refinement.temperature_context == "hot":
                    context_note = " The user added hot/summer context; remove or replace warm outerwear if it conflicts."
                elif outfit_refinement.temperature_context == "cold":
                    context_note = " The user added cold/evening context; add or keep warmth only where it helps."
                refinement_updates["editorial_guidance"] = [
                    *stylist_brief.editorial_guidance,
                    (
                        f"The user asked to change only the {slot_label}. "
                        "Keep every other selected piece and explain why the new choice works with them."
                        f"{context_note}"
                    ),
                ]
            else:
                refinement_updates["editorial_guidance"] = [
                    *stylist_brief.editorial_guidance,
                    (
                        "The user is refining the previous outfit — generate a visibly different look "
                        f"({outfit_refinement.refinement_kind})."
                    ),
                ]
            if outfit_refinement.increase_boldness:
                refinement_updates["creativity_level"] = min(
                    5,
                    max(stylist_brief.creativity_level, resolved_creativity or 0) + 1,
                )
            if outfit_refinement.increase_color:
                refinement_updates["color_emphasis"] = min(
                    1.0,
                    stylist_brief.color_emphasis + 0.28,
                )
            if outfit_refinement.increase_elegance:
                refinement_updates["styling_category"] = "Elegant"
                refinement_updates["creativity_level"] = max(
                    2,
                    min(stylist_brief.creativity_level, 3),
                )
            if outfit_refinement.increase_casual:
                refinement_updates["styling_category"] = "Classic"
                refinement_updates["creativity_level"] = max(
                    1,
                    min(stylist_brief.creativity_level, 2),
                )
            stylist_brief = stylist_brief.model_copy(update=refinement_updates)
            if outfit_refinement.increase_boldness or outfit_refinement.increase_color:
                resolved_creativity = int(refinement_updates.get("creativity_level", resolved_creativity or stylist_brief.creativity_level))

        few_shot_examples = (
            ()
            if intent_result.intent == AdelleIntent.STYLE_QUESTION
            else tuple(
                self._few_shot_selector.select(
                    intent=intent_result.intent,
                    creativity_level=stylist_brief.creativity_level,
                    style_profile_id=stylist_brief.style_profile_id,
                    occasion=stylist_brief.requested_occasion,
                    locale=infer_response_locale(payload),
                    user_message=payload.content,
                )
            )
        )
        timing.mark("stylist_brief_built")

        outfit_candidate: OutfitCandidate | None = None
        fashion_reasoning: FashionReasoningResult | None = None
        selection_context: object | None = None
        locked_item_ids: tuple[UUID, ...] = ()
        locked_outfit_items: tuple[dict[str, str], ...] = ()
        if intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION:
            from app.ai.recommendation.outfit_completeness import is_complete_outfit_request
            from app.ai.recommendation.user_outfit_constraints import parse_user_outfit_constraints

            parsed_constraints = parse_user_outfit_constraints(
                payload.content,
                wardrobe_items=list(wardrobe_context.wardrobe_items),
                history=wardrobe_context.conversation_history,
                extra_required_item_ids=tuple(payload.must_include_item_ids),
                extra_no_heels=_explicit_no_heels_for_message(payload.content),
            )
            persist_no_heels = _explicit_no_heels_for_message(payload.content)
            require_complete = parsed_constraints.require_complete_outfit or is_complete_outfit_request(
                payload.content
            )
            outfit_candidate, fashion_reasoning, selection_context = self._select_outfit_with_reasoning(
                wardrobe_context=wardrobe_context,
                user_id=user.id,
                conversation_id=conversation_id,
                occasion=resolved_occasion,
                season=resolved_season,
                style=resolved_style,
                stylist_brief=stylist_brief,
                user_message=payload.content,
                response_language=infer_response_locale(payload),
                extra_required_item_ids=tuple(payload.must_include_item_ids),
                extra_no_heels=_explicit_no_heels_for_message(payload.content),
                footwear_preference=outfit_state.footwear_preference if outfit_state else None,
                color_constraints=outfit_state.constraints if outfit_state else (),
                outfit_refinement=outfit_refinement,
                timing=timing,
            )
            timing.mark("outfit_selection_completed")
            if (
                outfit_refinement is not None
                and outfit_refinement.target_slots
                and outfit_candidate is not None
            ):
                from app.ai.recommendation.outfit_selection_diagnostics import log_outfit_refinement_diagnostics

                log_outfit_refinement_diagnostics(
                    conversation_id=conversation_id,
                    source="outfit_engine_refinement",
                    requested_slots=outfit_refinement.target_slots,
                    locked_item_ids=outfit_refinement.locked_item_ids,
                    original_item_ids=outfit_refinement.base_item_ids,
                    resulting_item_ids=tuple(outfit_candidate.item_ids),
                )
            if outfit_candidate is None and wardrobe_context.wardrobe_summary.total_items > 0:
                constraint_response = self._constraint_failure_response(
                    user=user,
                    conversation_id=conversation_id,
                    payload=payload,
                    started_at=started_at,
                    user_message=payload.content,
                    wardrobe_context=wardrobe_context,
                )
                if constraint_response is not None:
                    timing.mark("constraint_failure")
                    return self._finish_pipeline_response(constraint_response, timing)
            if outfit_candidate is None and wardrobe_context.wardrobe_summary.total_items > 0:
                engine_reason = self._resolve_incomplete_outfit_reason(
                    outfit_candidate_engine=self._outfit_candidate_engine,
                    validation_reason=None,
                    require_complete_outfit=require_complete,
                )
                self._log_outfit_engine_trace(
                    user_message=payload.content,
                    engine_reason=engine_reason,
                )
                timing.mark("incomplete_outfit_recommendation")
                return self._finish_pipeline_response(
                    self._handle_incomplete_outfit_recommendation(
                        user=user,
                        conversation_id=conversation_id,
                        payload=payload,
                        started_at=started_at,
                        reason=None,
                        engine_reason=engine_reason,
                    ),
                    timing,
                )
            if outfit_candidate is None and wardrobe_context.wardrobe_summary.total_items == 0:
                timing.mark("insufficient_wardrobe")
                return self._finish_pipeline_response(
                    self._handle_insufficient_wardrobe(
                        user=user,
                        conversation_id=conversation_id,
                        payload=payload,
                        started_at=started_at,
                        missing_categories=["tops", "bottoms", "shoes"],
                    ),
                    timing,
                )
            if outfit_candidate is not None:
                locked_item_ids = outfit_candidate.item_ids
                outfit_wardrobe_index = (
                    self._outfit_wardrobe_provider.get_index(user.id)
                    if self._outfit_wardrobe_provider is not None
                    else None
                )
                selected_items = self._renderable_outfit_resolver.resolve_items(
                    outfit_candidate.item_ids,
                    wardrobe_index=outfit_wardrobe_index,
                    fallback_context=wardrobe_context,
                )
                locked_outfit_items = tuple(selected_items)
                from app.ai.intelligence.color_strategy import enrich_outfit_color_context

                selected_colors = [item.get("color") for item in selected_items]
                detected, color_explanation, color_goals = enrich_outfit_color_context(
                    colors=selected_colors,
                    target_strategy=stylist_brief.color_strategy or "",
                    emphasis=stylist_brief.color_emphasis,
                    creativity_level=stylist_brief.creativity_level,
                )
                brief_update: dict[str, object] = {
                    "generated_outfit_item_ids": list(outfit_candidate.item_ids),
                    "selected_outfit_items": selected_items,
                    "outfit_engine_score": outfit_candidate.score,
                }
                if detected:
                    brief_update["color_relationship"] = detected
                if color_explanation:
                    brief_update["color_explanation"] = color_explanation

                outfit_explanation = None
                if selection_context is not None and selection_context.evaluation_reports:
                    from app.ai.fashion_intelligence.explanation_builder import OutfitExplanationBuilder

                    outfit_explanation = OutfitExplanationBuilder().build(
                        selected_index=selection_context.selected_index,
                        candidates=list(selection_context.candidates),
                        briefs=list(selection_context.briefs),
                        evaluation_reports=list(selection_context.evaluation_reports),
                        selected_items=selected_items,
                        style_profile_name=stylist_brief.style_profile_name,
                        style_profile_id=stylist_brief.style_profile_id,
                        color_relationship=detected or stylist_brief.color_relationship,
                    )

                if outfit_explanation is not None:
                    brief_update["outfit_explanation"] = outfit_explanation.to_prompt_payload()
                    brief_update["explanation_goals"] = outfit_explanation.narrative_seeds
                    brief_update["applied_fashion_principles"] = (
                        outfit_explanation.applied_fashion_principles
                    )
                    reasoning_text = " ".join(outfit_explanation.narrative_seeds[:2])
                    brief_update["fashion_reasoning_explanation"] = reasoning_text
                    if fashion_reasoning is not None:
                        brief_update["fashion_reasoning_confidence"] = fashion_reasoning.confidence
                else:
                    from app.ai.services.wardrobe_decision_explainer import explain_wardrobe_decisions

                    selected_context_items = [
                        item
                        for item in wardrobe_context.wardrobe_items
                        if item.id in set(outfit_candidate.item_ids)
                    ]
                    wardrobe_decision_notes = explain_wardrobe_decisions(
                        selected_context_items,
                        wardrobe_context.wardrobe_items,
                        excluded_colors=(
                            outfit_refinement.excluded_colors
                            if outfit_refinement is not None
                            else ()
                        ),
                    )
                    if wardrobe_decision_notes:
                        brief_update["explanation_goals"] = [
                            *stylist_brief.explanation_goals,
                            *wardrobe_decision_notes,
                        ]
                    if color_explanation:
                        existing_goals = list(
                            brief_update.get("explanation_goals") or stylist_brief.explanation_goals
                        )
                        brief_update["explanation_goals"] = [
                            *existing_goals,
                            color_explanation,
                            *color_goals,
                        ]
                    if fashion_reasoning is not None:
                        brief_update.update(
                            {
                                "applied_fashion_principles": [
                                    principle.principle
                                    for principle in fashion_reasoning.applied_principles
                                ],
                                "fashion_reasoning_explanation": fashion_reasoning.short_explanation,
                                "fashion_reasoning_confidence": fashion_reasoning.confidence,
                            }
                        )
                stylist_brief = stylist_brief.model_copy(update=brief_update)

            recommendation_validation = validate_outfit_recommendation(
                outfit_candidate=outfit_candidate,
                locked_item_ids=locked_item_ids,
                locked_outfit_items=locked_outfit_items,
            )
            if not recommendation_validation.is_valid:
                self._log_outfit_selection_pipeline_from_context(
                    user_id=user.id,
                    conversation_id=conversation_id,
                    wardrobe_context=wardrobe_context,
                    selection_context=selection_context,
                    outfit_candidate=outfit_candidate,
                    locked_outfit_items=locked_outfit_items,
                    validation=recommendation_validation,
                )
                engine_reason = self._resolve_incomplete_outfit_reason(
                    outfit_candidate_engine=self._outfit_candidate_engine,
                    validation_reason=recommendation_validation.reason,
                    require_complete_outfit=require_complete,
                    outfit_selected=True,
                )
                self._log_outfit_engine_trace(
                    user_message=payload.content,
                    engine_reason=engine_reason,
                )
                timing.mark("incomplete_outfit_recommendation")
                return self._finish_pipeline_response(
                    self._handle_incomplete_outfit_recommendation(
                        user=user,
                        conversation_id=conversation_id,
                        payload=payload,
                        started_at=started_at,
                        reason=recommendation_validation.reason,
                        engine_reason=engine_reason,
                    ),
                    timing,
                )

        skip_rag = should_skip_rag_retrieval(
            intent=intent_result.intent,
            locked_item_ids=locked_item_ids,
        )
        checkpoint("pre_rag")
        if skip_rag:
            retrieval_result = RetrievalResult(
                query=payload.content.strip(),
                documents=[],
                latency_ms=0,
            )
            timing.mark("rag_skipped")
            logger.info(
                "adelle_rag_skipped conversation_id=%s intent=%s reason=outfit_route",
                conversation_id,
                intent_result.intent.value,
            )
        else:
            rag_top_k = (
                self._config.rag_top_k_outfit
                if intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
                else 3
                if intent_result.intent == AdelleIntent.STYLE_QUESTION
                else self._config.rag_top_k
            )
            retrieval_result = self._knowledge_retriever.retrieve(
                query=payload.content,
                user_id=user.id,
                intent=intent_result.intent,
                wardrobe_context=wardrobe_context,
                top_k=rag_top_k,
            )
            timing.mark("rag_retrieved")

        style_qa = intent_result.intent == AdelleIntent.STYLE_QUESTION
        compact_mode = (
            intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
            or bool(locked_item_ids)
        )
        prompt_input = PromptBuildInput(
            intent=intent_result.intent,
            wardrobe_context=wardrobe_context,
            user_message=payload.content,
            retrieved_documents=tuple(retrieval_result.documents) if style_qa or not compact_mode else (),
            stylist_brief=stylist_brief,
            few_shot_examples=() if style_qa or compact_mode else few_shot_examples,
            selected_item_ids=locked_item_ids,
            compact_mode=compact_mode,
            style_qa=style_qa,
            locale=infer_response_locale(payload),
        )
        completion_request = self._prompt_builder.build_completion_request(
            prompt_input,
            temperature=0.2 if style_qa else self._config.temperature,
            max_output_tokens=160 if style_qa else self._config.max_output_tokens,
        )
        prompt_chars = sum(len(message.content) for message in completion_request.messages)
        logger.info(
            "adelle_prompt_built conversation_id=%s intent=%s message_count=%d total_chars=%d compact=%s selected_items=%d",
            conversation_id,
            intent_result.intent.value,
            len(completion_request.messages),
            prompt_chars,
            compact_mode,
            len(locked_item_ids),
        )
        prompt_token_breakdown = measure_prompt_tokens(
            system_content=completion_request.messages[0].content
            if completion_request.messages
            else "",
            wardrobe_context=wardrobe_context,
            user_message=payload.content,
            retrieved_documents=tuple(retrieval_result.documents),
            stylist_brief=stylist_brief,
            few_shot_examples=prompt_input.few_shot_examples,
            selected_item_ids=locked_item_ids,
            compact_mode=compact_mode,
            completion_request=completion_request,
        )
        timing.mark("prompt_built")

        completion = self._complete_with_grounding_retries(
            completion_request=completion_request,
            validation_context=ValidationContext(
                intent=intent_result.intent,
                allowed_item_ids=self._collect_item_ids(wardrobe_context),
                allowed_outfit_ids=self._collect_outfit_ids(wardrobe_context),
                owned_shopping_signatures=self._collect_owned_shopping_signatures(wardrobe_context),
                backend_fashion_scores=stylist_brief.fashion_scores,
                locked_outfit_item_ids=locked_item_ids,
                locked_outfit_score=outfit_candidate.score if outfit_candidate else None,
                locked_outfit_occasion=resolved_occasion,
                locked_outfit_style=resolved_style,
                locked_outfit_applied_principles=tuple(stylist_brief.applied_fashion_principles),
                locked_outfit_confidence=(
                    fashion_reasoning.confidence if fashion_reasoning is not None else None
                ),
                locked_outfit_reasoning_summary=(
                    stylist_brief.fashion_reasoning_explanation
                    if stylist_brief.fashion_reasoning_explanation
                    else (
                        fashion_reasoning.short_explanation if fashion_reasoning is not None else None
                    )
                ),
                locked_outfit_items=locked_outfit_items,
                locked_outfit_taste=_taste_for_caption(wardrobe_context),
                user_message=payload.content,
                response_locale=infer_response_locale(payload),
            ),
            conversation_id=conversation_id,
            intent=intent_result.intent,
            timing=timing,
            skip_visible_stream=bool(
                intent_result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
                and locked_item_ids
            ),
            response_locale=infer_response_locale(payload),
        )
        try:
            while True:
                yield next(completion)
        except StopIteration as stop:
            raw_response, validation_result = stop.value
        timing.mark("main_llm_completed")
        log_prompt_token_breakdown(
            prompt_token_breakdown.with_output(raw_response),
            conversation_id=conversation_id,
            intent=intent_result.intent.value,
            compact_mode=compact_mode,
        )
        logger.info(
            "adelle_llm_raw_response conversation_id=%s intent=%s length=%d",
            conversation_id,
            intent_result.intent.value,
            len(raw_response),
        )
        logger.info(
            "adelle_validation_success conversation_id=%s intent=%s repaired=%s",
            conversation_id,
            intent_result.intent.value,
            validation_result.repaired,
        )

        enriched_output = self._response_enricher.enrich(
            validation_result.output,
            wardrobe_context=wardrobe_context,
            model_name=self._config.model_name,
            intent=intent_result.intent,
        )
        timing.mark("response_enriched")

        structured_response = AdelleStructuredResponse.model_validate(
            enriched_output.model_dump(
                exclude={"assistant_message"},
            )
        )
        structured_response, assistant_message = self._enrich_generated_outfit_response(
            structured_response,
            assistant_message=enriched_output.assistant_message,
            wardrobe_context=wardrobe_context,
            locked_item_ids=locked_item_ids,
            locked_outfit_items=locked_outfit_items,
            resolved_occasion=resolved_occasion,
            resolved_style=resolved_style,
            resolved_season=resolved_season,
            fashion_reasoning=fashion_reasoning,
            outfit_refinement=outfit_refinement,
            conversation_seed=str(conversation_id),
            locale=infer_response_locale(payload),
        )
        enriched_output = enriched_output.model_copy(update={"assistant_message": assistant_message})
        structured_response = self._attach_engine_diagnostics(
            structured_response,
            developer_mode=payload.developer_mode,
        )
        structured_response = self._attach_conversation_metadata(
            structured_response,
            intent=intent_result.intent,
        )
        locale = infer_response_locale(payload)
        contracted = self._apply_response_contract(
            enriched_output.assistant_message,
            language=locale,
            response_type=(
                "outfit_refinement"
                if outfit_refinement is not None
                else "outfit"
                if structured_response.generated_outfit is not None
                else "text"
            ),
            has_outfit_ids=bool(
                structured_response.generated_outfit
                and structured_response.generated_outfit.item_ids
            ),
        )
        if contracted != enriched_output.assistant_message:
            enriched_output = enriched_output.model_copy(update={"assistant_message": contracted})
        repaired_message = self._repair_locale_taxonomy_leaks(
            enriched_output.assistant_message,
            wardrobe_context=wardrobe_context,
            locale=locale,
            has_outfit_ids=bool(
                structured_response.generated_outfit
                and structured_response.generated_outfit.item_ids
            ),
        )
        if repaired_message != enriched_output.assistant_message:
            enriched_output = enriched_output.model_copy(update={"assistant_message": repaired_message})
        structured_payload = structured_response.model_dump(mode="json")
        checkpoint("persist_exchange", conversation_id)

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=enriched_output.assistant_message,
            assistant_structured_payload=structured_payload,
        )
        if structured_response.generated_outfit is not None:
            conversation = self._conversation_repository.get_by_id_and_user(
                conversation_id,
                user.id,
            )
            if conversation is not None:
                from app.ai.recommendation.active_outfit_state import (
                    build_active_outfit_from_items,
                    persist_active_outfit,
                )
                from app.ai.recommendation.outfit_retry import clear_outfit_retry_state

                if locked_item_ids:
                    persist_items_by_id = {
                        item.id: item for item in wardrobe_context.wardrobe_items
                    }
                    if self._outfit_wardrobe_provider is not None:
                        persist_items_by_id = {
                            item.id: item
                            for item in self._outfit_wardrobe_provider.get_index(user.id).all_items()
                        }
                    active_state = build_active_outfit_from_items(
                        locked_item_ids,
                        items_by_id=persist_items_by_id,
                        style=resolved_style,
                        occasion=resolved_occasion,
                        season=resolved_season,
                    )
                    session_with_outfit = persist_active_outfit(
                        conversation.session_state,
                        active_state,
                    )
                    timing.mark("outfit_state_updated")
                else:
                    session_with_outfit = conversation.session_state
                cleared = clear_outfit_retry_state(session_with_outfit)
                next_session = cleared or session_with_outfit
                if persist_no_heels:
                    next_session = dict(next_session or {})
                    hard = dict(next_session.get("hard_constraints") or {})
                    hard["no_heels"] = True
                    next_session["hard_constraints"] = hard
                self._conversation_repository.update_session_state(
                    conversation,
                    next_session,
                )
        timing.mark("response_persisted")

        style_source = intent_result.source
        if intent_result.intent == AdelleIntent.STYLE_QUESTION:
            recovered = any("grounded fallback" in error for error in validation_result.validation_errors)
            if recovered:
                style_source = "recovery_fallback"
                logger.info(
                    "adelle_style_model_failed_language conversation_id=%s",
                    conversation_id,
                )
            else:
                style_source = "llm_reasoning"
                logger.info(
                    "adelle_style_llm_reasoning_answer conversation_id=%s intent_source=%s",
                    conversation_id,
                    style_source,
                )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        self._log_completion(
            conversation_id=conversation_id,
            intent=intent_result.intent,
            intent_source=style_source,
            latency_ms=latency_ms,
            validation_repaired=validation_result.repaired,
            validation_errors=validation_result.validation_errors,
            retrieved_documents=len(retrieval_result.documents),
        )

        logger.info(
            "adelle_response_ready conversation_id=%s intent=%s assistant_chars=%d",
            conversation_id,
            intent_result.intent.value,
            len(enriched_output.assistant_message),
        )

        return self._finish_pipeline_response(
            SendMessageResponse(
                conversation_id=conversation_id,
                intent=intent_result.intent,
                intent_source=style_source,
                user_message=self._to_message_response(user_message),
                assistant_message=self._to_message_response(assistant_message),
                structured_response=structured_response,
                debug_trace=self._developer_debug_trace(payload),
            ),
            timing,
        )

    def _handle_graceful_failure(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        exc: Exception,
        persist: bool = True,
    ) -> SendMessageResponse:
        """Persist a warm in-character recovery message instead of exposing errors."""
        from app.ai.persona.graceful_errors import (
            collect_used_graceful_phrases,
            graceful_error_message,
            graceful_outfit_failure_message,
        )
        from app.ai.recommendation.outfit_request_state import (
            build_outfit_request_state_for_message,
        )
        from app.ai.recommendation.outfit_retry import (
            SESSION_KEY,
            outfit_state_to_session_payload,
        )

        logger.error(
            "adelle_graceful_failure conversation_id=%s user_id=%s failure_type=%s",
            conversation_id,
            user.id,
            type(exc).__name__,
        )

        recent_messages = self._conversation_repository.list_recent_messages_by_conversation_and_user(
            conversation_id,
            user.id,
            limit=self._config.max_conversation_messages,
        )
        history = [
            conversation_history_entry_from_message(message)
            for message in recent_messages
        ]
        outfit_state = build_outfit_request_state_for_message(history, payload.content)
        used_graceful_phrases = collect_used_graceful_phrases(history)
        pending_retry = None
        if outfit_state.active and outfit_state.pending_field is None:
            if outfit_state.occasion or outfit_state.style or outfit_state.constraints:
                pending_retry = outfit_state_to_session_payload(outfit_state)

        conversation = self._conversation_repository.get_by_id_and_user(
            conversation_id,
            user.id,
        )
        if persist and conversation is not None and pending_retry is not None:
            session_state = dict(conversation.session_state or {})
            session_state[SESSION_KEY] = pending_retry
            self._conversation_repository.update_session_state(conversation, session_state)

        seed = f"{conversation_id}:{payload.content.strip()}"
        locale = infer_response_locale(payload)
        if pending_retry is not None:
            friendly_message = graceful_outfit_failure_message(
                seed=seed,
                exc=exc,
                exclude=used_graceful_phrases,
                locale=locale,
            )
            active_intent = AdelleIntent.OUTFIT_RECOMMENDATION.value
            intent = AdelleIntent.OUTFIT_RECOMMENDATION
            intent_source = "graceful_outfit_failure_recovery"
        else:
            if locale == "he":
                from app.ai.services.hebrew_style_answer import hebrew_style_fallback

                friendly_message = hebrew_style_fallback(payload.content)
            else:
                friendly_message = graceful_error_message(
                    seed=seed,
                    exc=exc,
                    exclude=used_graceful_phrases,
                )
            active_intent = None
            intent = AdelleIntent.STYLE_QUESTION
            intent_source = "graceful_error_recovery"

        structured_response = AdelleStructuredResponse(
            active_intent=active_intent,
        )
        if pending_retry is not None:
            structured_response = structured_response.model_copy(
                update={"active_intent": AdelleIntent.OUTFIT_RECOMMENDATION.value},
            )
        structured_payload = structured_response.model_dump(mode="json")
        if pending_retry is not None:
            structured_payload["pending_outfit_retry"] = True

        if persist:
            user_message, assistant_message = self._conversation_repository.add_message_exchange(
                conversation_id,
                user_content=payload.content.strip(),
                assistant_content=friendly_message,
                assistant_structured_payload=structured_payload,
            )
        else:
            from datetime import datetime, timezone

            from app.ai.schemas.message import MessageResponse

            now = datetime.now(timezone.utc)
            user_message = MessageResponse(
                id=uuid4(),
                role="user",
                content=payload.content.strip(),
                structured_payload=None,
                created_at=now,
            )
            assistant_message = MessageResponse(
                id=uuid4(),
                role="assistant",
                content=friendly_message,
                structured_payload=structured_response,
                created_at=now,
            )

        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.warning(
            "adelle_graceful_failure_response",
            extra={
                "conversation_id": str(conversation_id),
                "user_id": str(user.id),
                "latency_ms": latency_ms,
                "failure_type": type(exc).__name__,
                "outfit_retry_preserved": pending_retry is not None,
            },
        )

        if persist:
            user_payload = self._to_message_response(user_message)
            assistant_payload = self._to_message_response(assistant_message)
        else:
            user_payload = user_message
            assistant_payload = assistant_message

        result = SendMessageResponse(
            conversation_id=conversation_id,
            intent=intent,
            intent_source=intent_source,
            user_message=user_payload,
            assistant_message=assistant_payload,
            structured_response=structured_response,
        )
        if persist:
            from app.ai.generation_once import publish_current_generation

            publish_current_generation(result)
        return result

    def _handle_prompt_injection(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
    ) -> SendMessageResponse:
        """Persist a safe refusal without calling the LLM."""
        structured_response = AdelleStructuredResponse()
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=SAFE_REFUSAL_MESSAGE,
            assistant_structured_payload=structured_payload,
        )

        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.warning(
            "adelle_prompt_injection_blocked",
            extra={
                "conversation_id": str(conversation_id),
                "user_id": str(user.id),
                "latency_ms": latency_ms,
                "model": self._config.model_name,
            },
        )

        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.STYLE_QUESTION,
            intent_source="prompt_injection_refusal",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_conversational_closure(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
    ) -> SendMessageResponse:
        """Respond warmly to gratitude or compliments without continuing styling."""
        from app.ai.persona.conversational_responses import conversational_response_for_message

        message = conversational_response_for_message(
            payload.content,
            user_first_name=first_name_from_display_name(user.display_name),
            seed=str(conversation_id),
        )
        structured_response = AdelleStructuredResponse(active_intent="conversational_closure")
        structured_payload = structured_response.model_dump(mode="json")
        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_conversational_closure conversation_id=%s latency_ms=%d",
            conversation_id,
            latency_ms,
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.STYLE_QUESTION,
            intent_source="conversational_closure",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_personal_question(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        match: object,
    ) -> SendMessageResponse:
        """Return a canonical identity answer without calling the LLM."""
        from app.ai.persona.identity_knowledge import PersonalQuestionMatch

        assert isinstance(match, PersonalQuestionMatch)
        first_name = first_name_from_display_name(user.display_name)
        message = personalize_with_name(
            match.answer,
            first_name,
            seed=f"{conversation_id}:{match.topic}",
        )
        structured_response = AdelleStructuredResponse(
            active_intent=AdelleIntent.STYLE_QUESTION.value,
            identity_topic=match.topic,
        )
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )

        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_personal_question_answered conversation_id=%s topic=%s latency_ms=%d",
            conversation_id,
            match.topic,
            latency_ms,
        )

        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.STYLE_QUESTION,
            intent_source="personal_identity",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _resolve_calendar_styling_hint(
        self,
        user: User,
        message: str,
        *,
        wardrobe_context: WardrobeContext | None = None,
    ) -> object | None:
        """Resolve a scheduled calendar event into outfit consultation context."""
        if wardrobe_context is not None and wardrobe_context.calendar_event is not None:
            return wardrobe_context.calendar_event
        return self._wardrobe_context_builder.resolve_scheduled_event(user, message)

    def _persist_outfit_consultation(
        self,
        *,
        conversation_id: UUID,
        user: User,
        outfit_state: object,
        pending_field: str | None,
    ) -> None:
        """Persist in-progress consultation fields to conversation session state."""
        from app.ai.recommendation.outfit_request_state import OutfitRequestState, OutfitRequestStateMachine
        from app.ai.recommendation.outfit_retry import persist_outfit_consultation

        if not isinstance(outfit_state, OutfitRequestState):
            return
        conversation = self._conversation_repository.get_by_id_and_user(conversation_id, user.id)
        if conversation is None:
            return
        state = outfit_state
        if pending_field:
            state = OutfitRequestStateMachine.mark_clarification_pending(
                state,
                field_name=pending_field,
            )
        session_state = persist_outfit_consultation(conversation.session_state, state)
        self._conversation_repository.update_session_state(conversation, session_state)

    def _handle_clarification(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        intent_result: object,
        intent: AdelleIntent,
        question: str,
        clarification_field: str | None = None,
        user_first_name: str | None = None,
    ) -> SendMessageResponse:
        """Ask one follow-up question before producing a recommendation."""
        from app.ai.services.intent_detector import IntentDetectionResult

        assert isinstance(intent_result, IntentDetectionResult)
        personalized = personalize_with_name(
            question,
            user_first_name,
            seed=str(conversation_id),
        )
        field = clarification_field or OutfitRequestStateMachine.infer_pending_field(question)
        structured_response = AdelleStructuredResponse(
            clarification_field=field,
            active_intent=intent.value,
        )
        structured_response = self._attach_conversation_metadata(
            structured_response,
            intent=intent,
            clarification_field=field,
        )
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=personalized,
            assistant_structured_payload=structured_payload,
        )

        conversation = self._conversation_repository.get_by_id_and_user(conversation_id, user.id)
        if conversation is not None and intent == AdelleIntent.OUTFIT_RECOMMENDATION and field:
            from app.ai.recommendation.outfit_retry import merge_outfit_state_with_session, persist_outfit_consultation

            rebuilt = OutfitRequestStateMachine.mark_clarification_pending(
                OutfitRequestStateMachine.build_from_history(
                    [
                        conversation_history_entry_from_message(message)
                        for message in self._conversation_repository.list_recent_messages_by_conversation_and_user(
                            conversation_id,
                            user.id,
                            limit=self._config.max_conversation_messages,
                        )
                    ]
                ),
                field_name=field,
            )
            outfit_state = merge_outfit_state_with_session(rebuilt, conversation.session_state)
            session_state = persist_outfit_consultation(conversation.session_state, outfit_state)
            self._conversation_repository.update_session_state(conversation, session_state)

        latency_ms = int((time.perf_counter() - started_at) * 1000)
        intent_source = {
            AdelleIntent.OUTFIT_RECOMMENDATION: "outfit_clarification",
            AdelleIntent.SHOPPING_RECOMMENDATION: "shopping_clarification",
            AdelleIntent.ITEM_EVALUATION: "item_evaluation_clarification",
        }.get(intent, f"{intent.value}_clarification")
        logger.info(
            "adelle_recommendation_clarification",
            extra={
                "conversation_id": str(conversation_id),
                "user_id": str(user.id),
                "latency_ms": latency_ms,
                "intent": intent.value,
                "question": question,
                "clarification_field": field,
            },
        )

        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=intent,
            intent_source=intent_source,
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_outfit_clarification(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        intent_result: object,
        question: str,
        user_first_name: str | None = None,
    ) -> SendMessageResponse:
        """Backward-compatible wrapper for outfit clarification."""
        return self._handle_clarification(
            user=user,
            conversation_id=conversation_id,
            payload=payload,
            started_at=started_at,
            intent_result=intent_result,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            question=question,
            user_first_name=user_first_name,
        )

    def _handle_insufficient_wardrobe(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        missing_categories: list[str],
    ) -> SendMessageResponse:
        """Respond when the wardrobe cannot support a valid outfit."""
        category_label = missing_categories[0] if missing_categories else "pieces"
        template = pick_phrase(
            INSUFFICIENT_WARDROBE_RESPONSES,
            seed=category_label,
        )
        message = template.format(piece=category_label)
        structured_response = AdelleStructuredResponse(
            missing_categories=missing_categories,
        )
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )

        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_insufficient_wardrobe",
            extra={
                "conversation_id": str(conversation_id),
                "user_id": str(user.id),
                "latency_ms": latency_ms,
                "missing_categories": missing_categories,
            },
        )

        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            intent_source="insufficient_wardrobe",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _constraint_failure_response(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        user_message: str,
        wardrobe_context: WardrobeContext,
    ) -> SendMessageResponse | None:
        """Return a stylist answer when hard constraints cannot be satisfied."""
        from app.ai.intelligence.color_utils import (
            collect_garment_colors,
            garment_matches_requested_color,
        )
        from app.ai.recommendation.user_outfit_constraints import (
            merge_constraints_from_history,
            parse_user_outfit_constraints,
        )

        conversation = self._conversation_repository.get_by_id_and_user(conversation_id, user.id)
        constraints = merge_constraints_from_history(
            parse_user_outfit_constraints(
                user_message,
                wardrobe_items=list(wardrobe_context.wardrobe_items),
                history=wardrobe_context.conversation_history,
                extra_required_item_ids=tuple(payload.must_include_item_ids),
                extra_no_heels=_explicit_no_heels_for_message(payload.content),
            ),
            history=wardrobe_context.conversation_history,
            wardrobe_items=list(wardrobe_context.wardrobe_items),
        )
        engine = self._outfit_candidate_engine
        diagnostics = getattr(engine, "last_diagnostics", None)
        failure_reason = diagnostics.failure_reason if diagnostics is not None else None
        if failure_reason is None:
            return None

        locale = infer_response_locale(payload)
        hebrew = locale == "he"
        message: str | None = None
        intent_source = failure_reason
        follow_ups: list[object] = []

        if failure_reason == "heels_must_include_conflict":
            if hebrew:
                message = (
                    "הפריט שביקשת כולל עקב, אבל בפרופיל שלך מוגדר בלי עקבים. "
                    "אפשר להחליף את הנעליים המבוקשות, או לבנות לוק בלי הפריט הזה. "
                    "לא משנים את מגבלת בלי עקבים בלי בקשה מפורשת."
                )
            else:
                message = (
                    "The piece you asked to include has a heel, but your profile is set to no heels. "
                    "Swap the required shoes, or build a look without that item. "
                    "The no-heels limit stays unless you explicitly change it."
                )
            from app.ai.schemas.structured_response import FollowUpSuggestion

            follow_ups = [
                FollowUpSuggestion(
                    label="החליפי את הנעליים" if hebrew else "Swap the shoes",
                    message="תחליפי רק את הנעליים" if hebrew else "Change only the shoes",
                ),
                FollowUpSuggestion(
                    label="בני לוק בלי הפריט הזה" if hebrew else "Build without this piece",
                    message="בני לוק בלי הפריט הזה" if hebrew else "Build a look without that item",
                ),
            ]

        if failure_reason == "missing_requested_color" and constraints.requested_colors:
            color_label = ", ".join(constraints.requested_colors)
            wardrobe_has_color = any(
                garment_matches_requested_color(
                    garment_colors=collect_garment_colors(item.color),
                    requested_color=requested,
                )
                for item in wardrobe_context.wardrobe_items
                for requested in constraints.requested_colors
            )
            if wardrobe_has_color:
                return None
            if hebrew:
                message = (
                    f"עדיין אין בארון {color_label}. "
                    "רוצה את הלוק הקרוב ממה שיש, או הצעה מה להוסיף?"
                )
            else:
                message = (
                    f"I don't see {color_label} in your wardrobe yet. "
                    "Would you like me to build the closest look from what you own, "
                    "or suggest what to add?"
                )
        elif failure_reason == "missing_required_item" and constraints.matched_garment_phrase:
            phrase = constraints.matched_garment_phrase
            message = (
                f"לא מצאתי את {phrase} בארון כדי לבנות סביבו. רוצה לוק ממה שכבר יש?"
                if hebrew
                else (
                    f"I couldn't find {phrase} in your wardrobe to build around. "
                    "Would you like a look from what you already own instead?"
                )
            )
        elif failure_reason == "excluded_color_only" and constraints.excluded_colors:
            excluded = ", ".join(constraints.excluded_colors)
            message = (
                f"כל הארון כולל {excluded}, אז אי אפשר לבנות לוק בלי הצבע הזה עדיין."
                if hebrew
                else (
                    f"Everything in your wardrobe includes {excluded}, "
                    f"so I can't build a look without it yet. "
                    "Shall I suggest the closest alternative?"
                )
            )
        elif failure_reason == "no_non_heel_footwear":
            message = (
                "אין בארון נעליים שטוחות או עם עקב נמוך כרגע. אוכל להציע מה להוסיף."
                if hebrew
                else (
                    "I don't see flat or low shoes in your wardrobe right now. "
                    "I can suggest what to add."
                )
            )
        elif failure_reason == "dress_only_unavailable":
            message = (
                "אין בארון שמלה שמתאימה לבקשה. רוצה לוק בהפרדה במקום?"
                if hebrew
                else (
                    "I don't see a dress in your wardrobe that fits this request. "
                    "Would you like a separates look instead?"
                )
            )
        elif failure_reason == "locked_items_unavailable":
            message = (
                "לא הצלחתי לשמור את הפריטים שביקשת ולעמוד בכל האילוצים. תגידי מה לשנות."
                if hebrew
                else (
                    "I couldn't keep your requested pieces and still satisfy every constraint. "
                    "Tell me which part you'd like me to adjust."
                )
            )
        elif failure_reason in {"required_excluded_item_conflict", "locked_excluded_item_conflict"}:
            message = (
                "ביקשת גם לשמור פריט וגם להסיר אותו, אז אי אפשר לבנות לוק תקין בלי לבחור כיוון אחד."
                if hebrew
                else (
                    "You asked me to keep an item and exclude it at the same time. "
                    "Choose which direction matters more and I’ll rebuild from there."
                )
            )

        if message is None:
            return None

        structured_response = AdelleStructuredResponse(
            active_intent=AdelleIntent.OUTFIT_RECOMMENDATION.value,
            follow_up_suggestions=list(follow_ups),
        )
        structured_payload = structured_response.model_dump(mode="json")
        user_msg, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_constraint_failure conversation_id=%s reason=%s latency_ms=%d",
            conversation_id,
            intent_source,
            latency_ms,
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            intent_source=intent_source,
            user_message=self._to_message_response(user_msg),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_active_outfit_style_adjustment(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        active_outfit: object,
        wardrobe_context: WardrobeContext,
        conversation: object | None,
    ) -> SendMessageResponse:
        """Adjust styling direction for the active outfit without rebuilding it."""
        from app.ai.recommendation.active_outfit_state import (
            ActiveOutfitState,
            persist_active_outfit,
        )
        from app.ai.recommendation.outfit_refinement import parse_outfit_refinement
        from app.ai.schemas.structured_response import GeneratedOutfitRecommendation

        assert isinstance(active_outfit, ActiveOutfitState)
        refinement = parse_outfit_refinement(
            payload.content,
            history=wardrobe_context.conversation_history,
            wardrobe_items=list(wardrobe_context.wardrobe_items),
        )

        style = active_outfit.style
        occasion = active_outfit.occasion
        if refinement is not None:
            if refinement.increase_elegance:
                style = "classic"
            elif refinement.increase_casual:
                style = "casual"
            elif refinement.increase_boldness or refinement.increase_color:
                style = "bold"

        updated_outfit = active_outfit.with_style_context(style=style, occasion=occasion)
        items_by_id = {item.id: item for item in wardrobe_context.wardrobe_items}
        outfit_items = [
            items_by_id[item_id]
            for item_id in updated_outfit.item_ids
            if item_id in items_by_id
        ]
        focal = outfit_items[0].name.lower() if outfit_items else "this look"
        if refinement is not None and refinement.increase_elegance:
            message = (
                f"Let's keep {focal} as the anchor and read the look more elegantly — "
                "refined accessories or sharper proportions will do the work."
            )
        elif refinement is not None and refinement.increase_casual:
            message = (
                f"We can keep {focal} and ease the styling — softer layers or simpler accessories "
                "will make the outfit feel more relaxed."
            )
        elif refinement is not None and (refinement.increase_boldness or refinement.increase_color):
            message = (
                f"{focal.capitalize()} can stay — I'd push contrast or a stronger accessory "
                "to make the look bolder without starting over."
            )
        else:
            message = f"Let's refine the current look around {focal} rather than rebuilding it."

        metadata = self._build_generated_outfit_metadata_bundle(
            item_ids=updated_outfit.item_ids,
            items_by_id=items_by_id,
            wardrobe_items=list(wardrobe_context.wardrobe_items),
            occasion=updated_outfit.occasion,
            style=updated_outfit.style,
            season=updated_outfit.season,
            reasoning_summary=message,
            refinement_kind=refinement.refinement_kind if refinement is not None else None,
            locale=infer_response_locale(payload),
        )
        generated_outfit = GeneratedOutfitRecommendation(
            item_ids=list(updated_outfit.item_ids),
            overall_score=0.82,
            name=metadata["name"],
            dominant_palette=metadata["dominant_palette"],
            style_family=metadata["style_family"],
            style_label=metadata["style_family"],
            stylist_notes=metadata["stylist_notes"],
            occasion=updated_outfit.occasion,
            reasoning_summary=message,
            generated_from=["active_outfit_style_adjustment"],
        )
        structured_response = AdelleStructuredResponse(
            generated_outfit=generated_outfit,
            active_intent=AdelleIntent.OUTFIT_RECOMMENDATION.value,
        )
        structured_payload = structured_response.model_dump(mode="json")
        user_msg, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )
        if conversation is not None:
            session_state = persist_active_outfit(conversation.session_state, updated_outfit)
            self._conversation_repository.update_session_state(conversation, session_state)

        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_active_outfit_style_adjustment conversation_id=%s latency_ms=%d",
            conversation_id,
            latency_ms,
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            intent_source="active_outfit_style_adjustment",
            user_message=self._to_message_response(user_msg),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_outfit_slot_completion(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        active_outfit: object,
        completion_request: object,
        wardrobe_context: WardrobeContext,
        timing: PipelineTimingTracker,
    ) -> SendMessageResponse:
        """Complete one or more outfit slots from owned wardrobe items without restarting the look."""
        from app.ai.recommendation.active_outfit_state import ActiveOutfitState, persist_active_outfit
        from app.ai.recommendation.outfit_delta import validate_slot_mutation
        from app.ai.recommendation.outfit_completion import OutfitCompletionRequest
        from app.ai.recommendation.outfit_completion_explainer import explain_slot_completion
        from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext
        from app.ai.recommendation.outfit_slot_engine import complete_outfit_slot, item_matches_slot
        from app.ai.schemas.structured_response import GeneratedOutfitRecommendation

        assert isinstance(active_outfit, ActiveOutfitState)
        assert isinstance(completion_request, OutfitCompletionRequest)

        if self._outfit_wardrobe_provider is not None:
            engine_wardrobe_items = self._outfit_wardrobe_provider.get_index(user.id).all_items()
        else:
            wardrobe_context = self._wardrobe_context_builder.ensure_all_footwear_in_context(
                wardrobe_context,
                user.id,
            )
            engine_wardrobe_items = wardrobe_context.wardrobe_items
        items_by_id = {item.id: item for item in engine_wardrobe_items}
        scoring_context = OutfitScoringContext(
            occasion=active_outfit.occasion,
            season=active_outfit.season,
            style=active_outfit.style,
        )
        timing.mark("slot_candidates_retrieved")

        working_outfit = active_outfit
        explanation_parts: list[str] = []
        last_result = None
        any_wardrobe_gap = False
        replacing_existing = False
        requested_slots = completion_request.slots
        remove_existing = completion_request.remove_existing

        for slot in requested_slots:
            if remove_existing:
                before_thermal = None
                after_thermal = None
                if completion_request.temperature_context == "cooler":
                    from app.ai.recommendation.thermal_semantics import outfit_thermal_burden

                    before_thermal = outfit_thermal_burden(
                        working_outfit.item_ids,
                        items_by_id=items_by_id,
                    )
                if slot in working_outfit.selected_items:
                    timing.mark("slot_removed")
                working_outfit = working_outfit.without_slot(slot, items_by_id=items_by_id)
                if completion_request.temperature_context == "cooler":
                    from app.ai.recommendation.outfit_validator import validate_outfit_structure
                    from app.ai.recommendation.thermal_semantics import outfit_thermal_burden

                    after_thermal = outfit_thermal_burden(
                        working_outfit.item_ids,
                        items_by_id=items_by_id,
                    )
                    remaining = [
                        items_by_id[item_id]
                        for item_id in working_outfit.item_ids
                        if item_id in items_by_id
                    ]
                    valid_after, _ = validate_outfit_structure(
                        tuple(remaining),
                        require_footwear=False,
                    )
                    if before_thermal is not None and (
                        not valid_after or after_thermal >= before_thermal
                    ):
                        any_wardrobe_gap = True
                explanation_parts.append(
                    self._localized_removed_slot_message(payload.locale, slot=slot)
                )
                continue
            previous_slot_item_id = working_outfit.selected_items.get(slot)
            if previous_slot_item_id is None:
                for item_id in working_outfit.extra_item_ids:
                    item = items_by_id.get(item_id)
                    if item is not None and item_matches_slot(item, slot):
                        previous_slot_item_id = item_id
                        break
            slot_replacing = (
                completion_request.replace_existing
                or slot in working_outfit.selected_items
                or previous_slot_item_id is not None
            )
            replacing_existing = replacing_existing or slot_replacing
            result = complete_outfit_slot(
                slot=slot,
                active_outfit=working_outfit,
                wardrobe_items=engine_wardrobe_items,
                scoring_context=scoring_context,
                excluded_item_ids=working_outfit.rejected_item_ids,
                previous_slot_item_id=previous_slot_item_id if slot_replacing else None,
            )
            if result is None:
                if not explanation_parts:
                    message = "I still have the current look in mind, but I couldn't find a wardrobe match for that piece yet."
                    structured_response = AdelleStructuredResponse()
                    structured_payload = structured_response.model_dump(mode="json")
                    user_message, assistant_message = self._conversation_repository.add_message_exchange(
                        conversation_id,
                        user_content=payload.content.strip(),
                        assistant_content=message,
                        assistant_structured_payload=structured_payload,
                    )
                    return SendMessageResponse(
                        conversation_id=conversation_id,
                        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                        intent_source="outfit_completion_failed",
                        user_message=self._to_message_response(user_message),
                        assistant_message=self._to_message_response(assistant_message),
                        structured_response=structured_response,
                    )
                break

            last_result = result
            if result.wardrobe_gap:
                any_wardrobe_gap = True
                timing.mark("wardrobe_gap_detected")
                working_outfit = working_outfit.without_slot_duplicates(items_by_id=items_by_id)
            else:
                timing.mark("wardrobe_match_found")
                working_outfit = working_outfit.with_slot(slot, result.item_id)
                working_outfit = working_outfit.without_slot_duplicates(items_by_id=items_by_id)
                if slot_replacing and previous_slot_item_id is not None:
                    working_outfit = working_outfit.with_rejected(previous_slot_item_id)

            outfit_items_for_explanation = [
                items_by_id[item_id]
                for item_id in working_outfit.item_ids
                if item_id in items_by_id
            ]
            explanation_parts.append(
                explain_slot_completion(
                    slot=slot,
                    selected_item=items_by_id.get(result.item_id),
                    outfit_items=outfit_items_for_explanation,
                    style=working_outfit.style,
                    occasion=working_outfit.occasion,
                    alternatives=result.alternatives,
                    items_by_id=items_by_id,
                    wardrobe_gap=result.wardrobe_gap,
                    gap_suggestion=result.gap_suggestion,
                    candidate_scores=result.candidate_scores,
                )
            )

        timing.mark("slot_candidates_scored")
        if last_result is None and not remove_existing:
            message = "I still have the current look in mind, but I couldn't find a wardrobe match for that piece yet."
            structured_response = AdelleStructuredResponse()
            structured_payload = structured_response.model_dump(mode="json")
            user_message, assistant_message = self._conversation_repository.add_message_exchange(
                conversation_id,
                user_content=payload.content.strip(),
                assistant_content=message,
                assistant_structured_payload=structured_payload,
            )
            return SendMessageResponse(
                conversation_id=conversation_id,
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                intent_source="outfit_completion_failed",
                user_message=self._to_message_response(user_message),
                assistant_message=self._to_message_response(assistant_message),
                structured_response=structured_response,
            )

        updated_outfit = working_outfit
        message = " ".join(explanation_parts)
        delta = validate_slot_mutation(
            before=active_outfit,
            after=updated_outfit,
            requested_slots=requested_slots,
            replace_existing=replacing_existing,
            remove_existing=remove_existing,
            wardrobe_gap=any_wardrobe_gap,
        )
        if not delta.validation_passed:
            logger.info(
                "adelle_outfit_delta_failed conversation_id=%s operation=%s slots=%s before=%s after=%s reason=%s",
                conversation_id,
                delta.operation,
                ",".join(delta.requested_slots),
                [str(item_id) for item_id in delta.before_item_ids],
                [str(item_id) for item_id in delta.after_item_ids],
                delta.failure_reason,
            )
            message = self._localized_slot_failure_message(
                payload.locale,
                requested_slots=requested_slots,
            )
            structured_response = AdelleStructuredResponse()
            structured_payload = structured_response.model_dump(mode="json")
            user_message, assistant_message = self._conversation_repository.add_message_exchange(
                conversation_id,
                user_content=payload.content.strip(),
                assistant_content=message,
                assistant_structured_payload=structured_payload,
            )
            return SendMessageResponse(
                conversation_id=conversation_id,
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                intent_source="outfit_mutation_failed",
                user_message=self._to_message_response(user_message),
                assistant_message=self._to_message_response(assistant_message),
                structured_response=structured_response,
            )

        from app.ai.recommendation.outfit_selection_diagnostics import log_outfit_refinement_diagnostics

        locked_item_ids = tuple(
            item_id
            for slot_name, item_id in active_outfit.selected_items.items()
            if slot_name not in requested_slots
        )
        log_outfit_refinement_diagnostics(
            conversation_id=conversation_id,
            source="outfit_slot_completion",
            requested_slots=requested_slots,
            locked_item_ids=locked_item_ids,
            original_item_ids=active_outfit.item_ids,
            resulting_item_ids=updated_outfit.item_ids,
            replace_existing=replacing_existing,
            wardrobe_gap=any_wardrobe_gap,
        )

        generated_outfit: GeneratedOutfitRecommendation | None = None
        from app.ai.recommendation.active_outfit_state import enforce_one_item_per_slot

        outfit_items_for_card = enforce_one_item_per_slot(
            updated_outfit.item_ids,
            items_by_id=items_by_id,
        )
        selected_item = items_by_id.get(last_result.item_id) if last_result is not None else None
        if outfit_items_for_card and (selected_item is not None or any_wardrobe_gap or remove_existing):
            metadata = self._build_generated_outfit_metadata_bundle(
                item_ids=outfit_items_for_card,
                items_by_id=items_by_id,
                wardrobe_items=engine_wardrobe_items,
                occasion=updated_outfit.occasion,
                style=updated_outfit.style,
                season=updated_outfit.season,
                reasoning_summary=message,
                locale=infer_response_locale(payload),
            )
            generated_outfit = GeneratedOutfitRecommendation(
                item_ids=list(outfit_items_for_card),
                overall_score=(
                    min(1.0, max(0.0, last_result.score / 10.0))
                    if last_result is not None
                    else 0.75
                ),
                name=metadata["name"],
                dominant_palette=metadata["dominant_palette"],
                style_family=metadata["style_family"],
                style_label=metadata["style_family"],
                stylist_notes=metadata["stylist_notes"],
                occasion=updated_outfit.occasion,
                reasoning_summary=message,
                generated_from=["outfit_slot_engine", "wardrobe_first"],
            )

        structured_response = AdelleStructuredResponse(
            generated_outfit=generated_outfit,
            active_intent=AdelleIntent.OUTFIT_RECOMMENDATION.value,
        )
        structured_payload = structured_response.model_dump(mode="json")
        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )

        conversation = self._conversation_repository.get_by_id_and_user(conversation_id, user.id)
        if conversation is not None and not any_wardrobe_gap:
            session_state = persist_active_outfit(conversation.session_state, updated_outfit)
            self._conversation_repository.update_session_state(conversation, session_state)
            timing.mark("outfit_state_updated")

        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_outfit_slot_completion conversation_id=%s slot=%s wardrobe_gap=%s validation_passed=%s changed_item_ids=%s latency_ms=%d",
            conversation_id,
            ",".join(requested_slots),
            any_wardrobe_gap,
            delta.validation_passed,
            [str(item_id) for item_id in delta.changed_item_ids],
            latency_ms,
        )

        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            intent_source="outfit_completion",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    @staticmethod
    def _localized_slot_failure_message(
        locale: str | None,
        *,
        requested_slots: tuple[str, ...],
    ) -> str:
        language = (locale or "").strip().lower()
        if language.startswith("he"):
            return "לא מצאתי חלופה מתאימה בארון לשינוי הזה, אז לא שיניתי את הלוק."
        slot = requested_slots[0].replace("_", " ") if requested_slots else "piece"
        return f"I couldn't find a valid alternative for that {slot}, so I kept the look unchanged."

    @staticmethod
    def _localized_removed_slot_message(locale: str | None, *, slot: str) -> str:
        language = (locale or "").strip().lower()
        if language.startswith("he"):
            labels = {
                "shoes": "את הנעליים",
                "outerwear": "את הז'קט",
                "bag": "את התיק",
            }
            return f"הורדתי {labels.get(slot, 'את הפריט')} מהלוק ושמרתי את שאר הבחירות."
        labels = {
            "shoes": "the shoes",
            "outerwear": "the jacket",
            "bag": "the bag",
        }
        return f"I removed {labels.get(slot, 'that piece')} from the look and kept the rest unchanged."

    def _handle_save_active_outfit(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        active_outfit: object,
        wardrobe_context: WardrobeContext,
    ) -> SendMessageResponse:
        """Persist the active look to the user's outfit collection."""
        from app.ai.recommendation.active_outfit_state import ActiveOutfitState
        from app.schemas.outfit import OutfitCreate

        assert isinstance(active_outfit, ActiveOutfitState)
        items_by_id = {item.id: item for item in wardrobe_context.wardrobe_items}
        item_ids = [item_id for item_id in active_outfit.item_ids if item_id in items_by_id]
        if not item_ids:
            message = "I still have the look in mind, but I couldn't save it until the pieces are in your wardrobe."
            structured_response = AdelleStructuredResponse(active_intent=AdelleIntent.OUTFIT_RECOMMENDATION.value)
            user_message, assistant_message = self._conversation_repository.add_message_exchange(
                conversation_id,
                user_content=payload.content.strip(),
                assistant_content=message,
                assistant_structured_payload=structured_response.model_dump(mode="json"),
            )
            return SendMessageResponse(
                conversation_id=conversation_id,
                intent=AdelleIntent.OUTFIT_RECOMMENDATION,
                intent_source="save_outfit_failed",
                user_message=self._to_message_response(user_message),
                assistant_message=self._to_message_response(assistant_message),
                structured_response=structured_response,
            )

        metadata = self._build_generated_outfit_metadata_bundle(
            item_ids=tuple(item_ids),
            items_by_id=items_by_id,
            wardrobe_items=list(wardrobe_context.wardrobe_items),
            occasion=active_outfit.occasion,
            style=active_outfit.style,
            season=active_outfit.season,
            locale=infer_response_locale(payload),
        )
        outfit_name = str(metadata.get("name") or "Saved look")
        saved_outfit_id: UUID | None = None
        if self._outfit_service is not None:
            from app.services.outfit_service import OutfitService

            assert isinstance(self._outfit_service, OutfitService)
            created = self._outfit_service.create_outfit(
                user,
                OutfitCreate(
                    name=outfit_name,
                    occasion=active_outfit.occasion,
                    season=active_outfit.season,
                    style_label=active_outfit.style,
                    generated_by="adelle",
                    source_conversation_id=conversation_id,
                ),
            )
            saved_outfit_id = created.id
            for item_id in item_ids:
                self._outfit_service.add_outfit_item(user, created.id, item_id)

        message = (
            f"Done — I've saved {outfit_name} to your outfits."
            if saved_outfit_id is not None
            else f"I've noted {outfit_name}. You can save it from your Outfits page when you're ready."
        )
        structured_response = AdelleStructuredResponse(
            active_intent=AdelleIntent.OUTFIT_RECOMMENDATION.value,
        )
        structured_payload = structured_response.model_dump(mode="json")
        if saved_outfit_id is not None:
            structured_payload["saved_outfit_id"] = str(saved_outfit_id)
        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_save_active_outfit conversation_id=%s outfit_id=%s latency_ms=%d",
            conversation_id,
            saved_outfit_id,
            latency_ms,
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            intent_source="save_outfit",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _evaluate_bridal_wardrobe_gap(
        self,
        *,
        user_id: UUID,
        participant_role: str | None,
        dress_code: str | None,
        wardrobe_context: WardrobeContext,
    ) -> str | None:
        """Return a user-facing gap message when the wardrobe lacks bridal attire."""
        from app.ai.recommendation.occasion_context import (
            assess_occasion_wardrobe_fit,
            bridal_wardrobe_gap_message,
        )

        wardrobe_items = list(wardrobe_context.wardrobe_items)
        if self._outfit_wardrobe_provider is not None:
            wardrobe_items = self._outfit_wardrobe_provider.get_index(user_id).all_items()
        assessment = assess_occasion_wardrobe_fit(
            participant_role=participant_role,
            dress_code=dress_code,
            wardrobe_items=wardrobe_items,
        )
        if assessment is None or assessment.is_suitable:
            return None
        return bridal_wardrobe_gap_message(assessment=assessment)

    def _evaluate_style_outfit_fit(
        self,
        *,
        item_ids: tuple[UUID, ...],
        resolved_style: str | None,
        wardrobe_context: WardrobeContext,
    ) -> str | None:
        """Return a note when the selected outfit only partially matches the requested style."""
        from app.ai.recommendation.style_profile_fit import (
            assess_style_wardrobe_coverage,
            score_garment_style_fit,
            style_wardrobe_gap_message,
        )

        if not resolved_style or not item_ids:
            return None

        wardrobe_items = list(wardrobe_context.wardrobe_items)
        items_by_id = {item.id: item for item in wardrobe_items}
        selected = [items_by_id[item_id] for item_id in item_ids if item_id in items_by_id]
        if not selected:
            return None

        assessment = assess_style_wardrobe_coverage(
            style_id=resolved_style,
            wardrobe_items=wardrobe_items,
        )
        weak_names = tuple(
            item.name
            for item in selected
            if score_garment_style_fit(item, resolved_style).score < 1.5
        )
        outfit_scores = [score_garment_style_fit(item, resolved_style).score for item in selected]
        average_fit = sum(outfit_scores) / len(outfit_scores)
        if assessment is not None and (assessment.is_limited or average_fit < 2.0):
            return style_wardrobe_gap_message(
                style_id=resolved_style,
                assessment=assessment,
                weak_item_names=weak_names,
            )
        return None

    def _handle_bridal_wardrobe_gap(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        message: str,
    ) -> SendMessageResponse:
        """Respond when the wardrobe cannot support a bridal outfit request."""
        from app.ai.schemas.structured_response import AdelleStructuredResponse

        structured_response = AdelleStructuredResponse(
            active_intent=AdelleIntent.OUTFIT_RECOMMENDATION.value,
        )
        structured_payload = structured_response.model_dump(mode="json")
        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_bridal_wardrobe_gap conversation_id=%s user_id=%s latency_ms=%d",
            conversation_id,
            user.id,
            latency_ms,
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            intent_source="bridal_wardrobe_gap",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_incomplete_outfit_recommendation(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        reason: OutfitRecommendationFailureReason | None,
        engine_reason: str | None = None,
    ) -> SendMessageResponse:
        """Respond when no renderable outfit recommendation exists."""
        deterministic_reason = engine_reason or (reason.value if reason else "unknown")
        message = incomplete_outfit_message(
            reason=deterministic_reason,
            seed=f"{conversation_id}:{deterministic_reason}",
            locale=infer_response_locale(payload),
        )
        structured_response = AdelleStructuredResponse()
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=message,
            assistant_structured_payload=structured_payload,
        )

        latency_ms = int((time.perf_counter() - started_at) * 1000)
        logger.info(
            "adelle_incomplete_outfit_recommendation",
            extra={
                "conversation_id": str(conversation_id),
                "user_id": str(user.id),
                "latency_ms": latency_ms,
                "reason": reason.value if reason else None,
                "engine_reason": engine_reason,
            },
        )

        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            intent_source="incomplete_outfit_recommendation",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _log_outfit_selection_pipeline(
        self,
        *,
        user_id: UUID,
        conversation_id: UUID | None,
        wardrobe_context: object,
        wardrobe_index: object | None,
        candidates: list[OutfitCandidate],
        briefs: list[object],
        evaluation_reports: list[object],
        selected_index: int | None,
        outfit_candidate: OutfitCandidate | None,
        locked_outfit_items: tuple[dict[str, str], ...] | None = None,
        validation: object | None = None,
    ) -> None:
        """Emit structured outfit pipeline diagnostics without changing selection behavior."""
        from app.ai.recommendation.outfit_selection_diagnostics import (
            OutfitSelectionDiagnostics,
            build_candidate_diagnostics,
            classify_evaluation_reports,
            finalize_validation_diagnostics,
            map_validation_to_pipeline_outcome,
            populate_index_diagnostics,
        )
        from app.ai.fashion_intelligence.schemas import FashionEvaluationReport
        from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief
        from app.ai.schemas.wardrobe_context import WardrobeContext
        from app.ai.services.outfit_recommendation_validator import OutfitRecommendationValidation
        from app.ai.wardrobe_index.schemas import WardrobeIndex

        assert isinstance(wardrobe_context, WardrobeContext)
        typed_reports = [
            report for report in evaluation_reports if isinstance(report, FashionEvaluationReport)
        ]
        typed_briefs = [brief for brief in briefs if isinstance(brief, OutfitCandidateBrief)]
        valid_count, invalid_count = classify_evaluation_reports(typed_reports)
        diagnostics = OutfitSelectionDiagnostics(
            engine_candidate_count=len(candidates),
            evaluated_candidate_count=len(typed_briefs),
            evaluation_report_count=len(typed_reports),
            valid_report_count=valid_count,
            invalid_report_count=invalid_count,
            selected_candidate_index=selected_index,
            locked_item_count=len(outfit_candidate.item_ids) if outfit_candidate is not None else 0,
            renderable_item_count=len(locked_outfit_items or ()),
        )
        populate_index_diagnostics(
            diagnostics,
            wardrobe_index=wardrobe_index if isinstance(wardrobe_index, WardrobeIndex) else None,
            wardrobe_context_item_count=len(wardrobe_context.wardrobe_items),
        )
        if selected_index is not None and candidates:
            diagnostics.candidates = build_candidate_diagnostics(
                candidates=candidates,
                briefs=typed_briefs,
                evaluation_reports=typed_reports,
                selected_index=selected_index,
            )
            winner_diag = next(
                (entry for entry in diagnostics.candidates if entry.selected),
                None,
            )
            if winner_diag is not None:
                diagnostics.winning_engine_score = winner_diag.engine_score
                diagnostics.winning_intelligence_score = winner_diag.intelligence_score
                diagnostics.winning_quality_score = winner_diag.quality_score
        if isinstance(validation, OutfitRecommendationValidation):
            finalize_validation_diagnostics(diagnostics, validation=validation)
        diagnostics.pipeline_outcome = map_validation_to_pipeline_outcome(
            outfit_candidate=outfit_candidate,
            validation=validation if isinstance(validation, OutfitRecommendationValidation) else None,
        )
        if outfit_candidate is None and hasattr(self._outfit_candidate_engine, "last_diagnostics"):
            engine_diag = getattr(self._outfit_candidate_engine, "last_diagnostics", None)
            if engine_diag is not None:
                diagnostics.pipeline_outcome = f"no_engine_candidate:{engine_diag.primary_failure_reason()}"
        diagnostics.log_summary(user_id=user_id, conversation_id=conversation_id)

    def _log_outfit_selection_pipeline_from_context(
        self,
        *,
        user_id: UUID,
        conversation_id: UUID | None,
        wardrobe_context: object,
        selection_context: object | None,
        outfit_candidate: OutfitCandidate | None,
        locked_outfit_items: tuple[dict[str, str], ...] | None = None,
        validation: object | None = None,
    ) -> None:
        """Log pipeline diagnostics using artifacts from outfit selection."""
        from app.ai.fashion_intelligence.selection import OutfitSelectionContext

        wardrobe_index = (
            self._outfit_wardrobe_provider.get_index(user_id)
            if self._outfit_wardrobe_provider is not None
            else None
        )
        if isinstance(selection_context, OutfitSelectionContext):
            self._log_outfit_selection_pipeline(
                user_id=user_id,
                conversation_id=conversation_id,
                wardrobe_context=wardrobe_context,
                wardrobe_index=wardrobe_index,
                candidates=list(selection_context.candidates),
                briefs=list(selection_context.briefs),
                evaluation_reports=list(selection_context.evaluation_reports),
                selected_index=selection_context.selected_index,
                outfit_candidate=outfit_candidate,
                locked_outfit_items=locked_outfit_items,
                validation=validation,
            )
            return
        self._log_outfit_selection_pipeline(
            user_id=user_id,
            conversation_id=conversation_id,
            wardrobe_context=wardrobe_context,
            wardrobe_index=wardrobe_index,
            candidates=[],
            briefs=[],
            evaluation_reports=[],
            selected_index=None,
            outfit_candidate=outfit_candidate,
            locked_outfit_items=locked_outfit_items,
            validation=validation,
        )

    def _plan_with_fashion_brain(
        self,
        *,
        candidates: list[OutfitCandidate],
        items_by_id: dict[UUID, WardrobeItemContext],
        user_constraints: object,
        wardrobe_context: WardrobeContext,
        occasion: str | None,
        season: str | None,
        style: str | None,
        user_message: str,
        response_language: str | None = None,
    ) -> tuple[OutfitCandidate | None, FashionReasoningResult | None]:
        from app.ai.providers.fashion import FashionHardConstraints
        from app.ai.providers.personal_brain import personal_context_from_profile
        from app.ai.recommendation.candidate_retrieval import pool_from_outfits
        from app.ai.recommendation.outfit_planner import OutfitPlanner, build_plan_request
        from app.ai.recommendation.outfit_request_state import extract_activity, extract_free_text_occasion
        from app.ai.styling.styling_context import StylingContext

        planner = self._outfit_planner
        if not isinstance(planner, OutfitPlanner):
            return None, None
        refinement = getattr(user_constraints, "refinement", None)
        rejected = []
        if refinement is not None:
            rejected = [list(sig) for sig in getattr(refinement, "rejected_signatures", ()) or ()]
        hard = FashionHardConstraints(
            no_heels=bool(getattr(user_constraints, "no_heels", False)),
            must_include_item_ids=list(getattr(user_constraints, "required_item_ids", ()) or ()),
            must_exclude_item_ids=list(getattr(user_constraints, "excluded_item_ids", ()) or ()),
            locked_item_ids=list(getattr(user_constraints, "locked_item_ids", ()) or ()),
            rejected_signatures=rejected,
        )
        from app.ai.recommendation.engine_buckets import engine_bucket
        from app.ai.recommendation.footwear import is_heeled_footwear

        shoe_items = [
            item
            for item in items_by_id.values()
            if engine_bucket(item.category, item.name, metadata=item.fashion_metadata) == "shoe"
        ]
        heel_count = sum(1 for item in shoe_items if is_heeled_footwear(item))
        logger.info(
            "[adele-outfit] no_heels_source=%s no_heels_value=%s explicit_constraint=%s "
            "available_shoe_count=%s available_heel_count=%s available_non_heel_count=%s",
            "current_message" if hard.no_heels else "unset",
            hard.no_heels,
            hard.no_heels,
            len(shoe_items),
            heel_count,
            len(shoe_items) - heel_count,
        )
        from app.ai.services.response_language import resolve_response_language

        resolved_language = resolve_response_language(
            content=user_message,
            ui_locale=response_language,
        ).resolved_response_language
        styling = StylingContext(
            occasion=occasion,
            season=season,
            desired_style=style,
            no_heels=hard.no_heels,
            must_include_item_ids=hard.must_include_item_ids,
            must_exclude_item_ids=hard.must_exclude_item_ids,
            activity=extract_activity(user_message),
            free_text_occasion=extract_free_text_occasion(user_message),
            locale=resolved_language,
        )
        request = build_plan_request(
            styling=styling,
            constraints=hard,
            personal=personal_context_from_profile(wardrobe_context.user_preference_profile),
            user_intent=user_message,
            response_language=resolved_language,
        )
        result = planner.plan(pool=pool_from_outfits(candidates, items_by_id), request=request)
        if result.candidate is None and candidates:
            logger.warning("[adele-outfit] stage=planner error_type=no_plan fail_closed=true")
            return None, None
        if result.candidate is None:
            return None, None
        explanation = result.plan.explanation.strip() or (
            "נבחר מהארון שלך." if resolved_language == "he" else "Chosen from your wardrobe."
        )
        reasoning = FashionReasoningResult(
            winning_item_ids=tuple(result.candidate.item_ids),
            confidence=result.plan.confidence,
            short_explanation=explanation,
            rejected_candidate_indexes=[],
            selected_candidate_index=0,
        )
        return result.candidate, reasoning

    @staticmethod
    def _reuse_outfit_if_no_heels_already_met(
        *,
        user_message: str,
        refinement: object | None,
        items_by_id: dict[UUID, WardrobeItemContext],
    ) -> OutfitCandidate | None:
        """Keep the current look when no-heels is already satisfied."""
        import re

        from app.ai.recommendation.engine_buckets import engine_bucket
        from app.ai.recommendation.footwear import is_heeled_footwear
        from app.ai.recommendation.outfit_refinement import OutfitRefinementContext

        if "תחליפ" in user_message.lower() or re.search(r"\b(?:swap|change|replace)\b", user_message, re.I):
            return None
        if not isinstance(refinement, OutfitRefinementContext) or not refinement.base_item_ids:
            return None
        shoe_items = [
            items_by_id[item_id]
            for item_id in refinement.base_item_ids
            if item_id in items_by_id
            and engine_bucket(
                items_by_id[item_id].category,
                items_by_id[item_id].name,
                metadata=items_by_id[item_id].fashion_metadata,
            )
            == "shoe"
        ]
        if not shoe_items:
            return None
        if any(is_heeled_footwear(item) for item in shoe_items):
            return None
        return OutfitCandidate(
            item_ids=tuple(refinement.base_item_ids),
            score=1.0,
            rationale_tags=("no_heels_already_met",),
        )

    def _select_outfit_with_reasoning(
        self,
        *,
        wardrobe_context: WardrobeContext,
        user_id: UUID,
        conversation_id: UUID | None = None,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: object,
        user_message: str,
        response_language: str | None = None,
        extra_required_item_ids: tuple = (),
        extra_no_heels: bool = False,
        footwear_preference: str | None = None,
        color_constraints: tuple[str, ...] = (),
        outfit_refinement: object | None = None,
        timing: PipelineTimingTracker | None = None,
    ) -> tuple[OutfitCandidate | None, FashionReasoningResult | None, object | None]:
        """Generate engine candidates and select the strongest via fashion reasoning."""
        import re

        from app.ai.fashion_intelligence.selection import OutfitSelectionContext
        from app.ai.intelligence.schemas import StylistBrief

        if self._outfit_candidate_engine is None:
            return None, None, None
        assert isinstance(stylist_brief, StylistBrief)
        engine = self._outfit_candidate_engine
        wardrobe_index = (
            self._outfit_wardrobe_provider.get_index(user_id)
            if self._outfit_wardrobe_provider is not None
            else None
        )
        engine_wardrobe_items = (
            wardrobe_index.all_items()
            if wardrobe_index is not None
            else list(wardrobe_context.wardrobe_items)
        )
        engine_items_by_id = {item.id: item for item in engine_wardrobe_items}
        from app.ai.recommendation.user_outfit_constraints import (
            UserOutfitConstraints,
            merge_constraints_from_history,
            parse_user_outfit_constraints,
        )

        user_constraints = merge_constraints_from_history(
            parse_user_outfit_constraints(
                user_message,
                wardrobe_items=engine_wardrobe_items,
                history=wardrobe_context.conversation_history,
                extra_required_item_ids=tuple(extra_required_item_ids),
                extra_no_heels=extra_no_heels,
            ),
            history=wardrobe_context.conversation_history,
            wardrobe_items=engine_wardrobe_items,
        )
        from app.ai.recommendation.outfit_refinement import OutfitRefinementContext

        if isinstance(outfit_refinement, OutfitRefinementContext):
            excluded = tuple(
                dict.fromkeys(
                    [*user_constraints.excluded_colors, *outfit_refinement.excluded_colors]
                )
            )
            user_constraints = UserOutfitConstraints(
                required_item_ids=user_constraints.required_item_ids,
                requested_colors=user_constraints.requested_colors,
                excluded_colors=excluded,
                excluded_categories=user_constraints.excluded_categories,
                no_heels=user_constraints.no_heels,
                only_dresses=user_constraints.only_dresses,
                surprise_mode=user_constraints.surprise_mode or outfit_refinement.refinement_kind == "different",
                creative_exploration=(
                    user_constraints.creative_exploration
                    or outfit_refinement.increase_boldness
                    or outfit_refinement.increase_color
                ),
                wardrobe_only=user_constraints.wardrobe_only,
                require_complete_outfit=user_constraints.require_complete_outfit,
                matched_garment_phrase=user_constraints.matched_garment_phrase,
                locked_item_ids=outfit_refinement.locked_item_ids,
                excluded_item_ids=outfit_refinement.excluded_item_ids,
                refinement=outfit_refinement,
                temperature_intent=(
                    outfit_refinement.temperature_context
                    or user_constraints.temperature_intent
                ),
                weather_intent=user_constraints.weather_intent,
            )
            if outfit_refinement.increase_boldness:
                stylist_brief = stylist_brief.model_copy(
                    update={
                        "creativity_level": max(int(stylist_brief.creativity_level or 3), 4),
                        "color_emphasis": max(stylist_brief.color_emphasis, 0.72),
                    }
                )
            if outfit_refinement.increase_elegance:
                style = style or "elegant"
        if user_constraints.no_heels and (
            "בלי עקב" in user_message or re.search(r"\bno\s+heels?\b", user_message, re.I)
        ):
            reused = self._reuse_outfit_if_no_heels_already_met(
                user_message=user_message,
                refinement=outfit_refinement if isinstance(outfit_refinement, OutfitRefinementContext) else None,
                items_by_id=engine_items_by_id,
            )
            if reused is not None:
                return reused, None, None
        if user_constraints.creative_exploration and stylist_brief.color_emphasis < 0.65:
            stylist_brief = stylist_brief.model_copy(update={"color_emphasis": 0.72})
        if not hasattr(engine, "generate_candidates"):
            if hasattr(engine, "generate_best"):
                candidate = engine.generate_best(
                    wardrobe_context=wardrobe_context,
                    occasion=occasion,
                    season=season,
                    style=style,
                    stylist_brief=stylist_brief,
                    footwear_preference=footwear_preference,
                    color_constraints=color_constraints,
                    wardrobe_index=wardrobe_index,
                )
                if candidate is None or not candidate.item_ids:
                    return None, None, None
                return candidate, None, None
            return None, None, None

        candidates = [
            candidate
            for candidate in engine.generate_candidates(
                wardrobe_context=wardrobe_context,
                occasion=occasion,
                season=season,
                style=style,
                stylist_brief=stylist_brief,
                footwear_preference=footwear_preference,
                color_constraints=color_constraints,
                user_constraints=user_constraints,
                wardrobe_index=wardrobe_index,
                limit=12,
            )
            if candidate.item_ids
        ]
        if (
            user_constraints.refinement is not None
            and user_constraints.refinement.require_different_outfit
            and user_constraints.refinement.rejected_signatures
        ):
            rejected_looks = {
                frozenset(signature)
                for signature in user_constraints.refinement.rejected_signatures
            }
            distinct = [
                candidate
                for candidate in candidates
                if frozenset(candidate.item_ids) not in rejected_looks
            ]
            if distinct:
                candidates = distinct
        from app.ai.recommendation.outfit_validator import filter_exclusive_valid_candidates

        candidates = filter_exclusive_valid_candidates(
            candidates,
            items_by_id=engine_items_by_id,
        )
        if not candidates:
            self._log_outfit_selection_pipeline(
                user_id=user_id,
                conversation_id=conversation_id,
                wardrobe_context=wardrobe_context,
                wardrobe_index=wardrobe_index,
                candidates=[],
                briefs=[],
                evaluation_reports=[],
                selected_index=None,
                outfit_candidate=None,
            )
            return None, None, None

        if self._outfit_planner is not None:
            planned = self._plan_with_fashion_brain(
                candidates=candidates,
                items_by_id=engine_items_by_id,
                user_constraints=user_constraints,
                wardrobe_context=wardrobe_context,
                occasion=occasion,
                season=season,
                style=style,
                user_message=user_message,
                response_language=response_language,
            )
            if planned[0] is not None:
                winner, reasoning = planned
                try:
                    logged_briefs = build_candidate_briefs(
                        candidates=candidates,
                        wardrobe_context=wardrobe_context,
                        items_by_id=engine_items_by_id,
                    )
                except Exception as exc:
                    logger.error(
                        "outfit_candidate_briefs_failed conversation_id=%s failure_type=%s",
                        conversation_id,
                        type(exc).__name__,
                    )
                    logged_briefs = []
                self._log_outfit_selection_pipeline(
                    user_id=user_id,
                    conversation_id=conversation_id,
                    wardrobe_context=wardrobe_context,
                    wardrobe_index=wardrobe_index,
                    candidates=candidates,
                    briefs=logged_briefs,
                    evaluation_reports=[],
                    selected_index=0,
                    outfit_candidate=winner,
                )
                return winner, reasoning, None
            logger.warning("[adele-outfit] stage=planner rejected_candidates fail_closed=true")
            return None, None, None

        briefs = build_candidate_briefs(
            candidates=candidates,
            wardrobe_context=wardrobe_context,
            items_by_id=engine_items_by_id,
        )
        evaluation_reports = []
        if self._outfit_fashion_intelligence_engine is not None:
            from app.ai.fashion_intelligence.knowledge_support import enrich_evaluation_context
            from app.ai.fashion_intelligence.selection import resolve_outfit_selection
            from app.ai.intelligence.schemas import ColorCompositionMode
            from app.ai.wardrobe_intelligence.schemas import GoalProfile, extract_goal_from_message
            from app.ai.wardrobe_intelligence.service import WardrobeIntelligenceService

            wardrobe_analysis = (
                WardrobeIntelligenceService().analyze(wardrobe_index)
                if wardrobe_index is not None
                else wardrobe_context.wardrobe_analysis
            )
            message_goal = extract_goal_from_message(user_message)
            goal_profile = wardrobe_context.goal_profile or GoalProfile()
            if message_goal is not None:
                merged_goals = list(goal_profile.active_goals)
                if message_goal not in merged_goals:
                    merged_goals.insert(0, message_goal)
                goal_profile = GoalProfile(
                    active_goals=merged_goals,
                    primary_goal=merged_goals[0],
                )
            elif not goal_profile.has_active_goals():
                goal_profile = None

            eval_context = OutfitFashionIntelligenceEngine.build_context(
                user_message=user_message,
                occasion=occasion,
                season=season,
                style=style,
                creativity_level=stylist_brief.creativity_level,
                wardrobe_context=wardrobe_context,
                color_strategy=stylist_brief.color_strategy,
                color_strategy_reason=stylist_brief.color_strategy_reason,
                color_emphasis=stylist_brief.color_emphasis,
                user_preference_profile=wardrobe_context.user_preference_profile,
                wardrobe_analysis=wardrobe_analysis,
                goal_profile=goal_profile,
            )
            eval_context = enrich_evaluation_context(
                eval_context,
                candidates=briefs,
                japanese_color_mode=(
                    stylist_brief.color_composition_mode == ColorCompositionMode.JAPANESE_HARMONY
                ),
            )
            evaluation_reports = self._outfit_fashion_intelligence_engine.evaluate_candidates(
                candidates=briefs,
                context=eval_context,
            )
        if timing is not None:
            timing.mark("outfit_candidates_evaluated")

        if len(candidates) == 1 and not evaluation_reports:
            winner = candidates[0]
            self._log_outfit_selection_pipeline(
                user_id=user_id,
                conversation_id=conversation_id,
                wardrobe_context=wardrobe_context,
                wardrobe_index=wardrobe_index,
                candidates=candidates,
                briefs=briefs,
                evaluation_reports=evaluation_reports,
                selected_index=0,
                outfit_candidate=winner,
            )
            return winner, None, None

        from app.ai.fashion_reasoning.skip_policy import build_deterministic_reasoning_result

        if evaluation_reports:
            if timing is not None:
                timing.mark("fashion_intelligence_ranker_selected")
            selection = resolve_outfit_selection(
                candidates=candidates,
                evaluation_reports=evaluation_reports,
                items_by_id=engine_items_by_id,
            )
            selected_index = selection.selected_candidate_index
            winner = candidates[selected_index]
            reasoning = build_deterministic_reasoning_result(
                candidates=candidates,
                evaluation_reports=evaluation_reports,
                selected_candidate_index=selected_index,
            )
            llm_pick = self._llm_final_pass(
                user_message=user_message,
                occasion=occasion,
                season=season,
                style=style,
                stylist_brief=stylist_brief,
                briefs=briefs,
                evaluation_reports=evaluation_reports,
                wardrobe_context=wardrobe_context,
                candidates=candidates,
                user_constraints=user_constraints,
                deterministic_index=selected_index,
                items_by_id=engine_items_by_id,
            )
            if llm_pick is not None:
                selected_index, reasoning = llm_pick
                winner = candidates[selected_index]
                if timing is not None:
                    timing.mark("fashion_reasoning_final_pass_completed")
            selection_ctx = OutfitSelectionContext(
                candidates=tuple(candidates),
                briefs=tuple(briefs),
                evaluation_reports=tuple(evaluation_reports),
                selected_index=selected_index,
                reasoning=reasoning,
            )
            self._log_outfit_selection_pipeline(
                user_id=user_id,
                conversation_id=conversation_id,
                wardrobe_context=wardrobe_context,
                wardrobe_index=wardrobe_index,
                candidates=candidates,
                briefs=briefs,
                evaluation_reports=evaluation_reports,
                selected_index=selected_index,
                outfit_candidate=winner,
            )
            return (
                winner,
                reasoning,
                selection_ctx,
            )

        if self._fashion_reasoning_agent is None:
            winner = candidates[0]
            self._log_outfit_selection_pipeline(
                user_id=user_id,
                conversation_id=conversation_id,
                wardrobe_context=wardrobe_context,
                wardrobe_index=wardrobe_index,
                candidates=candidates,
                briefs=briefs,
                evaluation_reports=evaluation_reports,
                selected_index=0,
                outfit_candidate=winner,
            )
            return winner, None, None

        if timing is not None:
            timing.mark("fashion_reasoning_fallback_no_reports")
        reasoning = self._fashion_reasoning_agent.select_best(
            self._build_reasoning_request(
                user_message=user_message,
                occasion=occasion,
                season=season,
                style=style,
                stylist_brief=stylist_brief,
                briefs=briefs,
                evaluation_reports=evaluation_reports,
                wardrobe_context=wardrobe_context,
                candidates=candidates,
                user_constraints=user_constraints,
            )
        )
        if timing is not None:
            timing.mark("fashion_reasoning_llm_completed")
        from app.ai.recommendation.outfit_validator import select_first_exclusive_valid_candidate

        matched = next(
            (
                candidate
                for candidate in candidates
                if candidate.item_ids == reasoning.winning_item_ids
            ),
            None,
        )
        if matched is not None:
            exclusive_ok = select_first_exclusive_valid_candidate(
                [matched],
                items_by_id=engine_items_by_id,
            )
            winner = exclusive_ok or select_first_exclusive_valid_candidate(
                candidates,
                items_by_id=engine_items_by_id,
            ) or candidates[0]
        else:
            winner = select_first_exclusive_valid_candidate(
                candidates,
                items_by_id=engine_items_by_id,
            ) or candidates[0]
        selected_index = next(
            (
                index
                for index, candidate in enumerate(candidates)
                if candidate.item_ids == winner.item_ids
            ),
            0,
        )
        selection_ctx = OutfitSelectionContext(
            candidates=tuple(candidates),
            briefs=tuple(briefs),
            evaluation_reports=tuple(evaluation_reports),
            selected_index=selected_index,
            reasoning=reasoning,
        )
        self._log_outfit_selection_pipeline(
            user_id=user_id,
            conversation_id=conversation_id,
            wardrobe_context=wardrobe_context,
            wardrobe_index=wardrobe_index,
            candidates=candidates,
            briefs=briefs,
            evaluation_reports=evaluation_reports,
            selected_index=selected_index,
            outfit_candidate=winner,
        )
        return (
            winner,
            reasoning,
            selection_ctx,
        )

    def _llm_final_pass(
        self,
        *,
        user_message: str,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: object,
        briefs: list,
        evaluation_reports: list,
        wardrobe_context: WardrobeContext,
        candidates: list[OutfitCandidate],
        user_constraints: object | None,
        deterministic_index: int,
        items_by_id: dict,
    ) -> tuple[int, object] | None:
        """Let Adele's model make the final pick among the top engine candidates.

        Runs behind the scenes: the user never sees this reasoning. Every
        candidate already satisfies the hard constraints, so the model only
        chooses. Any failure returns None and the deterministic winner stands.
        """
        agent = self._fashion_reasoning_agent
        if (
            agent is None
            or not self._config.fashion_reasoning_llm_final_pass
            or len(candidates) < 2
            or getattr(agent, "_llm_gateway", None) is None
        ):
            return None
        try:
            from app.ai.recommendation.outfit_validator import select_first_exclusive_valid_candidate

            scores = {report.candidate_index: report.overall_score for report in evaluation_reports}
            order = sorted(
                range(len(candidates)),
                key=lambda index: scores.get(index, candidates[index].score * 10.0),
                reverse=True,
            )
            top = order[: max(2, self._config.fashion_reasoning_top_k)]
            if deterministic_index not in top:
                top = [deterministic_index, *top[:-1]]
            remap = {original: position for position, original in enumerate(top)}
            request = self._build_reasoning_request(
                user_message=user_message,
                occasion=occasion,
                season=season,
                style=style,
                stylist_brief=stylist_brief,
                briefs=briefs,
                evaluation_reports=evaluation_reports,
                wardrobe_context=wardrobe_context,
                candidates=candidates,
                user_constraints=user_constraints,
            )
            by_index = {brief.candidate_index: brief for brief in request.candidates}
            subset = request.model_copy(
                update={
                    "candidates": [
                        by_index[original].model_copy(update={"candidate_index": remap[original]})
                        for original in top
                    ],
                    "evaluation_reports": [
                        report.model_copy(update={"candidate_index": remap[report.candidate_index]})
                        for report in request.evaluation_reports
                        if report.candidate_index in remap
                    ],
                    "diversity_briefs": [
                        brief.model_copy(update={"candidate_index": remap[brief.candidate_index]})
                        for brief in request.diversity_briefs
                        if brief.candidate_index in remap
                    ],
                }
            )
            result = agent._select_with_llm(subset, agent._build_knowledge(subset))
            if result.selected_candidate_index >= len(top):
                return None
            original_index = top[result.selected_candidate_index]
            if not select_first_exclusive_valid_candidate(
                [candidates[original_index]], items_by_id=items_by_id
            ):
                return None
            result = result.model_copy(
                update={
                    "selected_candidate_index": original_index,
                    "rejected_candidate_indexes": [
                        index for index in top if index != original_index
                    ],
                }
            )
            return original_index, result
        except Exception:
            logger.warning("fashion_reasoning_final_pass_failed", exc_info=True)
            return None

    @staticmethod
    def _build_reasoning_request(

        *,
        user_message: str,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: object,
        briefs: list,
        evaluation_reports: list,
        wardrobe_context: WardrobeContext,
        candidates: list[OutfitCandidate],
        user_constraints: object | None = None,
    ) -> FashionReasoningRequest:
        from app.ai.intelligence.schemas import StylistBrief
        from app.ai.fashion_reasoning.schemas import CandidateDiversityBrief
        from app.ai.recommendation.outfit_diversity import (
            build_diversity_context,
            compute_diversity_adjustment,
            wants_repeat_outfit,
        )
        from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints

        assert isinstance(stylist_brief, StylistBrief)
        constraints = (
            user_constraints
            if isinstance(user_constraints, UserOutfitConstraints)
            else UserOutfitConstraints()
        )
        items_by_id = {item.id: item for item in wardrobe_context.wardrobe_items}
        repeat_requested = wants_repeat_outfit(
            user_message,
            history=wardrobe_context.conversation_history,
        )
        from app.ai.schemas.wardrobe_context import diversity_history

        diversity_context = build_diversity_context(
            diversity_history(wardrobe_context),
            items_by_id=items_by_id,
            repeat_requested=repeat_requested,
        )
        diversity_briefs: list[CandidateDiversityBrief] = []
        for index, candidate in enumerate(candidates):
            pieces = tuple(
                items_by_id[item_id]
                for item_id in candidate.item_ids
                if item_id in items_by_id
            )
            penalty, bonus = compute_diversity_adjustment(pieces, diversity_context)
            diversity_briefs.append(
                CandidateDiversityBrief(
                    candidate_index=index,
                    diversity_penalty=penalty,
                    diversity_bonus=bonus,
                )
            )
        return FashionReasoningRequest(
            user_message=user_message,
            occasion=occasion,
            season=season,
            style=style,
            creativity_level=stylist_brief.creativity_level,
            candidates=briefs,
            evaluation_reports=evaluation_reports,
            color_strategy=stylist_brief.color_strategy,
            color_strategy_reason=stylist_brief.color_strategy_reason,
            color_emphasis=stylist_brief.color_emphasis,
            diversity_briefs=diversity_briefs,
            repeat_requested=repeat_requested,
            surprise_mode=constraints.surprise_mode,
            required_item_ids=list(constraints.required_item_ids),
        )

    def _attach_engine_diagnostics(
        self,
        structured_response: AdelleStructuredResponse,
        *,
        developer_mode: bool,
    ) -> AdelleStructuredResponse:
        """Expose outfit engine diagnostics only in developer mode."""
        if not developer_mode:
            return structured_response
        diagnostics = self._resolve_engine_diagnostics()
        if diagnostics is None:
            return structured_response
        return structured_response.model_copy(update={"engine_diagnostics": diagnostics})

    def _resolve_engine_diagnostics(self) -> OutfitEngineDiagnosticsDetail | None:
        """Read diagnostics from the configured outfit engine, if available."""
        engine = self._outfit_candidate_engine
        if engine is None or not hasattr(engine, "last_diagnostics"):
            return None
        diagnostics = getattr(engine, "last_diagnostics", None)
        if diagnostics is None:
            return None
        payload = diagnostics.to_payload()
        selected_ids = payload.get("selected_candidate_ids") or []
        from uuid import UUID

        parsed_ids: list[UUID] = []
        for raw_id in selected_ids:
            try:
                parsed_ids.append(UUID(str(raw_id)))
            except (ValueError, TypeError, AttributeError):
                continue
        return OutfitEngineDiagnosticsDetail(
            database_item_count=int(payload.get("database_item_count") or 0),
            engine_item_count=int(payload.get("engine_item_count") or 0),
            bucket_counts=dict(payload.get("bucket_counts") or {}),
            candidates_evaluated=int(payload.get("candidates_evaluated") or 0),
            candidates_accepted=int(payload.get("candidates_accepted") or 0),
            candidate_rejections=dict(payload.get("candidate_rejections") or {}),
            candidate_rejection_samples=list(payload.get("candidate_rejection_samples") or []),
            garment_rejections=list(payload.get("garment_rejections") or []),
            failure_reason=payload.get("failure_reason"),  # type: ignore[arg-type]
            fallback_used=bool(payload.get("fallback_used")),
            compromise_reasons=list(payload.get("compromise_reasons") or []),
            selected_candidate_ids=parsed_ids,
            selected_candidate_score=payload.get("selected_candidate_score"),  # type: ignore[arg-type]
            color_strategy=payload.get("color_strategy"),  # type: ignore[arg-type]
            color_strategy_reason=payload.get("color_strategy_reason"),  # type: ignore[arg-type]
        )

    def _log_outfit_engine_trace(
        self,
        *,
        user_message: str,
        engine_reason: str | None,
    ) -> None:
        """Emit a full outfit engine execution trace for development debugging."""
        from app.ai.recommendation.outfit_engine_trace import trace_from_diagnostics
        from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints

        engine = self._outfit_candidate_engine
        if engine is None or not hasattr(engine, "last_diagnostics"):
            return
        diagnostics = getattr(engine, "last_diagnostics", None)
        if diagnostics is None or not hasattr(diagnostics, "bucket_counts"):
            return
        try:
            candidate_traces = getattr(engine, "last_candidate_traces", [])
            trace = trace_from_diagnostics(
                diagnostics,
                constraints=UserOutfitConstraints(),
                candidate_traces=candidate_traces,
            )
        except (TypeError, AttributeError, ValueError):
            logger.debug("outfit_engine_trace_skipped reason=diagnostics_unavailable")
            return
        trace.response_reason_code = engine_reason
        trace.log_summary(user_message=user_message)

    @staticmethod
    def _resolve_incomplete_outfit_reason(
        *,
        outfit_candidate_engine: OutfitCandidateEngine | None,
        validation_reason: OutfitRecommendationFailureReason | None,
        require_complete_outfit: bool = False,
        outfit_selected: bool = False,
    ) -> str:
        """Map validator and engine diagnostics to a deterministic failure reason."""
        if outfit_selected and validation_reason is not None:
            return validation_reason.value
        if outfit_candidate_engine is not None and hasattr(outfit_candidate_engine, "last_diagnostics"):
            diagnostics = getattr(outfit_candidate_engine, "last_diagnostics", None)
            if diagnostics is not None:
                return diagnostics.primary_failure_reason(
                    require_footwear=require_complete_outfit,
                )
        if validation_reason is not None:
            return validation_reason.value
        return "no_valid_combination"

    def _generate_outfit_candidate(
        self,
        *,
        wardrobe_context: WardrobeContext,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: object,
        footwear_preference: str | None = None,
        color_constraints: tuple[str, ...] = (),
    ) -> OutfitCandidate | None:
        """Run the deterministic outfit engine when configured."""
        from app.ai.intelligence.schemas import StylistBrief

        if self._outfit_candidate_engine is None:
            return None
        assert isinstance(stylist_brief, StylistBrief)
        engine = self._outfit_candidate_engine
        if hasattr(engine, "generate_best"):
            return engine.generate_best(
                wardrobe_context=wardrobe_context,
                occasion=occasion,
                season=season,
                style=style,
                stylist_brief=stylist_brief,
                footwear_preference=footwear_preference,
                color_constraints=color_constraints,
            )
        return None

    @staticmethod
    def _selected_outfit_items(
        wardrobe_context: object,
        item_ids: tuple[UUID, ...],
    ) -> list[dict[str, str]]:
        """Deprecated: use RenderableOutfitResolver with WardrobeIndex instead."""
        from app.ai.schemas.wardrobe_context import WardrobeContext

        assert isinstance(wardrobe_context, WardrobeContext)
        return RenderableOutfitResolver().resolve_items(
            item_ids,
            wardrobe_index=None,
            fallback_context=wardrobe_context,
        )

    def _iter_llm_tokens(self, request: LLMCompletionRequest) -> Iterator[str]:
        """Yield token pieces from stream() when the gateway implements it."""
        stream = getattr(self._llm_gateway, "stream", None)
        if isinstance(stream, types.MethodType):
            yield from stream(request)
            return
        yield self._llm_gateway.complete(request)

    def _complete_with_grounding_retries(
        self,
        *,
        completion_request: LLMCompletionRequest,
        validation_context: ValidationContext,
        conversation_id: UUID,
        intent: AdelleIntent,
        timing: PipelineTimingTracker | None = None,
        skip_visible_stream: bool = False,
        response_locale: str | None = None,
    ) -> Generator[str, None, tuple[str, ValidationResult]]:
        """Stream caption tokens, then return (raw_response, validation_result)."""
        request = completion_request
        last_raw = ""
        last_result: ValidationResult | None = None

        if skip_visible_stream and validation_context.locked_outfit_item_ids:
            fallback_message = build_outfit_caption(
                validation_context.locked_outfit_items,
                occasion=validation_context.locked_outfit_occasion,
                locale=response_locale,
                taste=validation_context.locked_outfit_taste,
            )
            fallback_raw = json.dumps(
                {
                    "assistant_message": fallback_message,
                    "recommended_item_ids": [
                        str(item_id) for item_id in validation_context.locked_outfit_item_ids
                    ],
                    "recommended_outfit_ids": [],
                    "missing_categories": [],
                    "shopping_recommendations": [],
                    "explanations": [],
                    "confidence": validation_context.locked_outfit_confidence or 0.85,
                }
            )
            if timing is not None:
                timing.mark("main_llm_skipped_locked_outfit")
            logger.info(
                "adelle_caption_llm_skipped conversation_id=%s reason=locked_outfit items=%s",
                conversation_id,
                len(validation_context.locked_outfit_item_ids),
            )
            return fallback_raw, self._response_validator.validate_and_repair(
                fallback_raw,
                validation_context,
            )

        for attempt in range(_MAX_CAPTION_GROUNDING_RETRIES + 1):
            try:
                if timing is not None:
                    timing.mark(f"main_llm_attempt_{attempt + 1}_started")
                pieces: list[str] = []
                visible = ""
                for token in self._iter_llm_tokens(request):
                    pieces.append(token)
                    if attempt == 0 and not skip_visible_stream:
                        caption = extract_assistant_message_prefix("".join(pieces))
                        if len(caption) > len(visible):
                            delta = caption[len(visible) :]
                            visible = caption
                            if delta:
                                yield delta
                last_raw = "".join(pieces)
                if timing is not None:
                    timing.mark(f"main_llm_attempt_{attempt + 1}_completed")
                last_result = self._response_validator.validate_and_repair(
                    last_raw,
                    validation_context,
                )
            except Exception as exc:
                logger.error(
                    "adelle_validation_failed conversation_id=%s intent=%s attempt=%d failure_type=%s",
                    conversation_id,
                    intent.value,
                    attempt,
                    type(exc).__name__,
                )
                raise

            if not last_result.grounding_failed:
                if attempt > 0:
                    logger.info(
                        "adelle_caption_grounding_recovered conversation_id=%s attempt=%d",
                        conversation_id,
                        attempt,
                    )
                return last_raw, last_result

            logger.warning(
                "adelle_caption_grounding_failed conversation_id=%s attempt=%d violation_count=%d",
                conversation_id,
                attempt,
                len(last_result.grounding_violations),
            )
            if attempt >= _MAX_CAPTION_GROUNDING_RETRIES:
                break

            correction = build_grounding_retry_instruction(
                validation_context.locked_outfit_items,
                tuple(last_result.grounding_violations),
            )
            request = self._append_grounding_correction_request(request, correction)

        assert last_result is not None
        if skip_visible_stream:
            fallback_message = build_outfit_caption(
                validation_context.locked_outfit_items,
                occasion=validation_context.locked_outfit_occasion,
                locale=response_locale,
                taste=validation_context.locked_outfit_taste,
            )
        else:
            fallback_message = build_grounded_fallback_caption(
                validation_context.locked_outfit_items,
                occasion=validation_context.locked_outfit_occasion,
                seed=str(conversation_id),
            )
        fallback_raw = json.dumps(
            {
                "assistant_message": fallback_message,
                "recommended_item_ids": [str(item_id) for item_id in validation_context.locked_outfit_item_ids],
                "recommended_outfit_ids": [],
                "missing_categories": [],
                "shopping_recommendations": [],
                "explanations": [],
                "confidence": validation_context.locked_outfit_confidence or 0.85,
            }
        )
        fallback_result = self._response_validator.validate_and_repair(
            fallback_raw,
            validation_context,
        )
        logger.warning(
            "adelle_caption_grounding_fallback conversation_id=%s violation_count=%d",
            conversation_id,
            len(last_result.grounding_violations),
        )
        return fallback_raw, fallback_result

    @staticmethod
    def _append_grounding_correction_request(
        request: LLMCompletionRequest,
        correction: str,
    ) -> LLMCompletionRequest:
        """Append a grounding correction instruction to the latest user turn."""
        messages = list(request.messages)
        if not messages:
            return request
        last_index = len(messages) - 1
        last_message = messages[last_index]
        if last_message.role != "user":
            messages.append(LLMMessage(role="user", content=correction))
        else:
            messages[last_index] = LLMMessage(
                role="user",
                content=f"{last_message.content.strip()}\n\n{correction}",
            )
        return LLMCompletionRequest(
            messages=tuple(messages),
            temperature=max(0.1, (request.temperature or 0.4) - 0.1),
            max_output_tokens=request.max_output_tokens,
            response_format=request.response_format,
        )

    @staticmethod
    def _collect_item_ids(wardrobe_context: object) -> frozenset[UUID]:
        from app.ai.schemas.wardrobe_context import WardrobeContext

        assert isinstance(wardrobe_context, WardrobeContext)
        item_ids: set[UUID] = set()
        for collection_name in (
            "wardrobe_items",
            "favorite_items",
            "recently_added",
        ):
            for item in getattr(wardrobe_context, collection_name):
                item_ids.add(item.id)
        for outfit in (*wardrobe_context.saved_outfits, *wardrobe_context.favorite_outfits):
            item_ids.update(outfit.item_ids)
        return frozenset(item_ids)

    @staticmethod
    def _collect_outfit_ids(wardrobe_context: object) -> frozenset[UUID]:
        from app.ai.schemas.wardrobe_context import WardrobeContext

        assert isinstance(wardrobe_context, WardrobeContext)
        outfit_ids: set[UUID] = set()
        for outfit in (*wardrobe_context.saved_outfits, *wardrobe_context.favorite_outfits):
            outfit_ids.add(outfit.id)
        return frozenset(outfit_ids)

    @staticmethod
    def _collect_owned_shopping_signatures(wardrobe_context: object) -> frozenset[str]:
        """Build normalized labels for owned items to filter duplicate shopping advice."""
        from app.ai.schemas.wardrobe_context import WardrobeContext

        assert isinstance(wardrobe_context, WardrobeContext)
        signatures: set[str] = set()
        seen_ids: set[UUID] = set()
        for collection_name in (
            "wardrobe_items",
            "favorite_items",
            "recently_added",
        ):
            for item in getattr(wardrobe_context, collection_name):
                if item.id in seen_ids:
                    continue
                seen_ids.add(item.id)
                parts = [part for part in (item.name, item.category, item.color) if part]
                if parts:
                    signatures.add(" ".join(parts))
                if item.name:
                    signatures.add(item.name)
                if item.category and item.color:
                    signatures.add(f"{item.color} {item.category}")
        return frozenset(signatures)

    def _filter_unowned_must_include(
        self,
        payload: MessageCreateRequest,
        wardrobe_context: WardrobeContext,
        *,
        user_id: UUID | None = None,
    ) -> MessageCreateRequest:
        """Drop must-include IDs that are not in the caller's wardrobe. Do not leak existence."""
        if not payload.must_include_item_ids:
            return payload
        owned = {item.id for item in wardrobe_context.wardrobe_items}
        if user_id is not None and self._outfit_wardrobe_provider is not None:
            owned.update(item.id for item in self._outfit_wardrobe_provider.get_index(user_id).all_items())
        kept = [item_id for item_id in payload.must_include_item_ids if item_id in owned]
        dropped = len(payload.must_include_item_ids) - len(kept)
        if dropped:
            logger.info("adelle_must_include_unowned_dropped count=%d", dropped)
            return payload.model_copy(update={"must_include_item_ids": kept})
        return payload

    def _maybe_grounded_style_response(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        intent_result: object,
        wardrobe_context: WardrobeContext,
        conversation: object | None,
    ) -> SendMessageResponse | None:
        """Answer factual style questions from curated knowledge without waiting on llama."""
        from app.ai.recommendation.active_outfit_state import restore_active_outfit
        from app.ai.services.intent_detector import IntentDetectionResult
        from app.ai.styling.knowledge_composer import (
            compose_grounded_style_answer,
            compose_outfit_explanation,
            compose_wardrobe_color_match,
        )
        from app.ai.styling.style_question import StyleAnswerPath, classify_style_question

        assert isinstance(intent_result, IntentDetectionResult)
        restore_items = list(wardrobe_context.wardrobe_items)
        if self._outfit_wardrobe_provider is not None:
            restore_items = self._outfit_wardrobe_provider.get_index(user.id).all_items()
        active_outfit = restore_active_outfit(
            session_state=getattr(conversation, "session_state", None),
            history=wardrobe_context.conversation_history,
            wardrobe_items=restore_items,
        )
        plan = classify_style_question(
            payload.content,
            history=list(wardrobe_context.conversation_history),
            has_active_outfit=bool(active_outfit and active_outfit.selected_items),
            locale=infer_response_locale(payload),
        )
        logger.info(
            "adelle_style_plan conversation_id=%s type=%s path=%s wardrobe=%s rag=%s llm=%s "
            "lang=%s domains=%s follow_up=%s",
            conversation_id,
            plan.question_type.value,
            plan.answer_path.value,
            plan.requires_wardrobe,
            plan.requires_rag,
            plan.requires_llm,
            plan.response_language,
            ",".join(plan.knowledge_domains),
            plan.follow_up,
        )
        previous = None
        for entry in reversed(wardrobe_context.conversation_history):
            if entry.role == "user":
                previous = entry.content
                break

        grounded = None
        source = "knowledge_answer"
        if plan.answer_path == StyleAnswerPath.EXPLAIN_OUTFIT and active_outfit is not None:
            items_by_id = {item.id: item for item in restore_items}
            items = [
                {
                    "name": item.name,
                    "color": item.color or "",
                    "category": item.category,
                    "subcategory": (item.fashion_metadata.subcategory if item.fashion_metadata else "") or "",
                    "layer_role": (item.fashion_metadata.layer_role if item.fashion_metadata else "") or "",
                    "pattern": (item.fashion_metadata.pattern if item.fashion_metadata else "") or "",
                    "pattern_scale": (item.fashion_metadata.pattern_scale if item.fashion_metadata else "") or "",
                    "material": (item.fashion_metadata.material if item.fashion_metadata else "") or "",
                    "texture": (item.fashion_metadata.texture if item.fashion_metadata else "") or "",
                    "fit": ((item.fashion_metadata.silhouette or item.fashion_metadata.fit) if item.fashion_metadata else "") or "",
                }
                for item_id in active_outfit.item_ids
                if (item := items_by_id.get(item_id)) is not None
            ]
            grounded = compose_outfit_explanation(items, language=plan.response_language)
            source = "knowledge_answer"
        elif intent_result.intent != AdelleIntent.STYLE_QUESTION:
            return None
        elif plan.answer_path == StyleAnswerPath.WARDROBE_INSPECT:
            grounded = compose_wardrobe_color_match(
                payload.content,
                items=list(wardrobe_context.wardrobe_items),
                language=plan.response_language,
                taste=_taste_for_caption(wardrobe_context),
            )
            source = "knowledge_answer"
        elif plan.answer_path == StyleAnswerPath.KNOWLEDGE:
            grounded = compose_grounded_style_answer(
                payload.content,
                plan,
                previous_message=previous,
                taste=_taste_for_caption(wardrobe_context),
            )
            source = "knowledge_answer"
        if grounded is None:
            return None
        structured_response = AdelleStructuredResponse(
            active_intent=AdelleIntent.STYLE_QUESTION.value,
            confidence=0.82 if source == "knowledge_answer" else None,
        )
        structured_response = self._attach_conversation_metadata(
            structured_response,
            intent=AdelleIntent.STYLE_QUESTION,
        )
        grounded_text = self._apply_response_contract(
            grounded.text,
            language=plan.response_language,
            response_type="text",
            has_outfit_ids=False,
        )
        structured_payload = structured_response.model_dump(mode="json")
        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=grounded_text,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        self._log_completion(
            conversation_id=conversation_id,
            intent=AdelleIntent.STYLE_QUESTION,
            intent_source=source,
            latency_ms=latency_ms,
            validation_repaired=False,
            validation_errors=[],
        )
        logger.info(
            "adelle_style_answer_source=%s domains=%s llm_used=false latency_ms=%d",
            grounded.source,
            ",".join(grounded.knowledge_domains),
            latency_ms,
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.STYLE_QUESTION,
            intent_source=source,
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
            debug_trace=self._developer_debug_trace(
                payload,
                extra={
                    "style_question_type": plan.question_type.value,
                    "answer_path": plan.answer_path.value,
                    "ollama_call_count": 0,
                },
            ),
        )

    @staticmethod
    def _is_wardrobe_color_advice_request(message: str, intent: AdelleIntent) -> bool:
        """Return True when the user wants a wardrobe color analysis."""
        from app.ai.recommendation.outfit_intent_patterns import is_outfit_generation_request

        if intent != AdelleIntent.STYLE_QUESTION:
            return False
        if is_outfit_generation_request(message):
            return False
        normalized = message.strip().lower()
        wardrobe_markers = (
            "wardrobe",
            "ארון",
            "my closet",
        )
        color_markers = (
            "what colors",
            "which colors",
            "colors work",
            "colours work",
            "color advice",
            "colour advice",
            "color palette",
            "colour palette",
            "color harmony",
            "colour harmony",
            "צבע",
        )
        has_wardrobe = any(marker in normalized or marker in message for marker in wardrobe_markers)
        has_color = any(marker in normalized or marker in message for marker in color_markers)
        return has_wardrobe and has_color

    def _handle_wardrobe_color_advice(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        intent_result: object,
        wardrobe_context: WardrobeContext,
        user_first_name: str | None,
    ) -> SendMessageResponse:
        """Analyze wardrobe colors immediately without clarification questions."""
        from app.ai.services.intent_detector import IntentDetectionResult
        from app.ai.services.wardrobe_color_advisor import WardrobeColorAdvisor

        assert isinstance(intent_result, IntentDetectionResult)
        wardrobe_index = (
            self._outfit_wardrobe_provider.get_index(user.id)
            if self._outfit_wardrobe_provider is not None
            else None
        )
        advisor = WardrobeColorAdvisor()
        report = advisor.build_report(wardrobe_context, wardrobe_index=wardrobe_index)
        narrative = report.narrative
        if user_first_name:
            narrative = f"{user_first_name}, I've reviewed your wardrobe palette.\n\n{narrative}"

        gap_entries = advisor.build_gap_entries(report)
        from app.ai.schemas.structured_response import WardrobeGapAnalysis

        structured_response = AdelleStructuredResponse(
            wardrobe_gaps=(
                WardrobeGapAnalysis(
                    gaps=gap_entries,
                    color_imbalances=gap_entries,
                    total_insight_count=len(gap_entries),
                )
                if gap_entries
                else None
            ),
            active_intent=AdelleIntent.STYLE_QUESTION.value,
        )
        structured_response = self._attach_conversation_metadata(
            structured_response,
            intent=AdelleIntent.STYLE_QUESTION,
        )
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=narrative,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        self._log_completion(
            conversation_id=conversation_id,
            intent=AdelleIntent.STYLE_QUESTION,
            intent_source="wardrobe_color_advisor",
            latency_ms=latency_ms,
            validation_repaired=False,
            validation_errors=[],
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.STYLE_QUESTION,
            intent_source="wardrobe_color_advisor",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_wardrobe_analysis(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        intent_result: object,
        wardrobe_context: WardrobeContext,
        user_first_name: str | None,
    ) -> SendMessageResponse:
        """Build wardrobe analysis from Phase 5 wardrobe intelligence without LLM reasoning."""
        from app.ai.services.intent_detector import IntentDetectionResult
        from app.ai.services.wardrobe_analysis_advisor import WardrobeAnalysisAdvisor

        assert isinstance(intent_result, IntentDetectionResult)
        if self._outfit_wardrobe_provider is None:
            narrative = (
                "I couldn't load your complete wardrobe for analysis just yet. "
                "Please try again in a moment."
            )
            structured_response = AdelleStructuredResponse(
                active_intent=AdelleIntent.WARDROBE_ANALYSIS.value,
            )
        else:
            wardrobe_index = self._outfit_wardrobe_provider.get_index(user.id)
            report = WardrobeAnalysisAdvisor().build_report(
                wardrobe_index,
                user_message=payload.content,
            )
            narrative = report.narrative
            if user_first_name:
                narrative = f"{user_first_name}, I've completed your wardrobe analysis.\n\n{narrative}"
            from app.ai.schemas.structured_response import WardrobeGapAnalysis

            structured_response = AdelleStructuredResponse(
                shopping_recommendations=list(report.shopping_recommendations),
                missing_categories=list(report.missing_categories),
                explanations=list(report.explanations),
                wardrobe_gaps=(
                    WardrobeGapAnalysis(
                        gaps=list(report.gap_entries),
                        total_insight_count=len(report.gap_entries),
                    )
                    if report.gap_entries
                    else None
                ),
                active_intent=AdelleIntent.WARDROBE_ANALYSIS.value,
            )
        structured_response = self._attach_conversation_metadata(
            structured_response,
            intent=AdelleIntent.WARDROBE_ANALYSIS,
        )
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=narrative,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        self._log_completion(
            conversation_id=conversation_id,
            intent=AdelleIntent.WARDROBE_ANALYSIS,
            intent_source="wardrobe_analysis_advisor",
            latency_ms=latency_ms,
            validation_repaired=False,
            validation_errors=[],
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.WARDROBE_ANALYSIS,
            intent_source="wardrobe_analysis_advisor",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_wardrobe_shopping_advice(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        intent_result: object,
        wardrobe_context: WardrobeContext,
        user_first_name: str | None,
    ) -> SendMessageResponse:
        """Build shopping advice from Phase 5 wardrobe intelligence without clarification."""
        from app.ai.services.intent_detector import IntentDetectionResult
        from app.ai.services.wardrobe_shopping_advisor import WardrobeShoppingAdvisor

        assert isinstance(intent_result, IntentDetectionResult)
        if self._outfit_wardrobe_provider is None:
            narrative = (
                "I couldn't load your complete wardrobe for shopping analysis just yet. "
                "Please try again in a moment."
            )
            structured_response = AdelleStructuredResponse(
                active_intent=AdelleIntent.SHOPPING_RECOMMENDATION.value,
            )
        else:
            wardrobe_index = self._outfit_wardrobe_provider.get_index(user.id)
            report = WardrobeShoppingAdvisor().build_report(wardrobe_index)
            narrative = report.narrative
            if user_first_name:
                narrative = f"{user_first_name}, I've reviewed your wardrobe.\n\n{narrative}"
            from app.ai.schemas.structured_response import WardrobeGapAnalysis

            structured_response = AdelleStructuredResponse(
                shopping_recommendations=list(report.shopping_recommendations),
                wardrobe_gaps=(
                    WardrobeGapAnalysis(
                        gaps=list(report.gap_entries),
                        total_insight_count=len(report.gap_entries),
                    )
                    if report.gap_entries
                    else None
                ),
                active_intent=AdelleIntent.SHOPPING_RECOMMENDATION.value,
            )
        structured_response = self._attach_conversation_metadata(
            structured_response,
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        )
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=narrative,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        self._log_completion(
            conversation_id=conversation_id,
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
            intent_source="wardrobe_shopping_advisor",
            latency_ms=latency_ms,
            validation_repaired=False,
            validation_errors=[],
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.SHOPPING_RECOMMENDATION,
            intent_source="wardrobe_shopping_advisor",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    def _handle_wardrobe_item_compatibility(
        self,
        *,
        user: User,
        conversation_id: UUID,
        payload: MessageCreateRequest,
        started_at: float,
        intent_result: object,
        wardrobe_context: WardrobeContext,
        user_first_name: str | None,
    ) -> SendMessageResponse:
        """Analyze candidate item compatibility using wardrobe intelligence."""
        from app.ai.services.intent_detector import IntentDetectionResult
        from app.ai.services.wardrobe_item_compatibility_advisor import (
            WardrobeItemCompatibilityAdvisor,
        )

        assert isinstance(intent_result, IntentDetectionResult)
        metadata = payload.item_evaluation_metadata
        if metadata is None:
            raise ValueError("Item evaluation metadata is required for compatibility analysis.")
        if self._outfit_wardrobe_provider is None:
            narrative = (
                "I couldn't load your complete wardrobe for item matching just yet. "
                "Please try again in a moment."
            )
            structured_response = AdelleStructuredResponse(
                active_intent=AdelleIntent.ITEM_EVALUATION.value,
            )
        else:
            wardrobe_index = self._outfit_wardrobe_provider.get_index(user.id)
            report = WardrobeItemCompatibilityAdvisor().build_report(
                candidate=metadata,
                wardrobe_index=wardrobe_index,
            )
            narrative = report.narrative
            if user_first_name:
                narrative = f"{user_first_name}, I've reviewed the piece against your wardrobe.\n\n{narrative}"
            structured_response = AdelleStructuredResponse(
                recommended_item_ids=list(report.recommended_item_ids),
                item_recommendations=list(report.item_recommendations),
                explanations=list(report.explanations),
                confidence=round(report.versatility_score, 2),
                active_intent=AdelleIntent.ITEM_EVALUATION.value,
            )
        structured_response = self._attach_conversation_metadata(
            structured_response,
            intent=AdelleIntent.ITEM_EVALUATION,
        )
        structured_payload = structured_response.model_dump(mode="json")

        user_message, assistant_message = self._conversation_repository.add_message_exchange(
            conversation_id,
            user_content=payload.content.strip(),
            assistant_content=narrative,
            assistant_structured_payload=structured_payload,
        )
        latency_ms = int((time.perf_counter() - started_at) * 1000)
        self._log_completion(
            conversation_id=conversation_id,
            intent=AdelleIntent.ITEM_EVALUATION,
            intent_source="wardrobe_item_compatibility_advisor",
            latency_ms=latency_ms,
            validation_repaired=False,
            validation_errors=[],
        )
        return SendMessageResponse(
            conversation_id=conversation_id,
            intent=AdelleIntent.ITEM_EVALUATION,
            intent_source="wardrobe_item_compatibility_advisor",
            user_message=self._to_message_response(user_message),
            assistant_message=self._to_message_response(assistant_message),
            structured_response=structured_response,
        )

    @staticmethod
    def _build_generated_outfit_metadata_bundle(
        *,
        item_ids: tuple[UUID, ...],
        items_by_id: dict[UUID, WardrobeItemContext],
        wardrobe_items: list[WardrobeItemContext],
        occasion: str | None,
        style: str | None,
        season: str | None,
        reasoning_summary: str | None = None,
        excluded_colors: tuple[str, ...] = (),
        refinement_kind: str | None = None,
        locale: str | None = None,
    ) -> dict[str, str | None]:
        """Build outfit metadata with deterministic wardrobe decision notes."""
        from app.ai.services.outfit_metadata_builder import build_generated_outfit_metadata
        from app.ai.services.wardrobe_decision_explainer import explain_wardrobe_decisions

        selected_items = [
            items_by_id[item_id] for item_id in item_ids if item_id in items_by_id
        ]
        return build_generated_outfit_metadata(
            item_ids=item_ids,
            items_by_id=items_by_id,
            occasion=occasion,
            style=style,
            season=season,
            reasoning_summary=reasoning_summary,
            wardrobe_decision_notes=explain_wardrobe_decisions(
                selected_items,
                wardrobe_items,
                excluded_colors=excluded_colors,
            ),
            refinement_kind=refinement_kind,
            locale=locale,
        )

    def _enrich_generated_outfit_response(
        self,
        structured_response: AdelleStructuredResponse,
        *,
        assistant_message: str,
        wardrobe_context: WardrobeContext,
        locked_item_ids: tuple[UUID, ...],
        locked_outfit_items: tuple[dict[str, str], ...],
        resolved_occasion: str | None,
        resolved_style: str | None,
        resolved_season: str | None,
        fashion_reasoning: FashionReasoningResult | None,
        outfit_refinement: object | None,
        conversation_seed: str,
        locale: str | None = None,
    ) -> tuple[AdelleStructuredResponse, str]:
        """Attach outfit metadata, item IDs, and a clean caption."""
        from app.ai.recommendation.outfit_refinement import OutfitRefinementContext
        from app.ai.schemas.structured_response import (
            GeneratedOutfitItemSnapshot,
            GeneratedOutfitRecommendation,
        )

        if not locked_item_ids:
            return structured_response, assistant_message

        if structured_response.generated_outfit is None:
            structured_response = structured_response.model_copy(
                update={
                    "generated_outfit": GeneratedOutfitRecommendation(
                        item_ids=list(locked_item_ids),
                        overall_score=0.75,
                        occasion=resolved_occasion,
                        style_label=resolved_style,
                    )
                }
            )

        structured_response = structured_response.model_copy(
            update={"recommended_item_ids": list(locked_item_ids)}
        )

        refinement_kind = (
            outfit_refinement.refinement_kind
            if isinstance(outfit_refinement, OutfitRefinementContext)
            else None
        )
        metadata = self._build_generated_outfit_metadata_bundle(
            item_ids=locked_item_ids,
            items_by_id={item.id: item for item in wardrobe_context.wardrobe_items},
            wardrobe_items=list(wardrobe_context.wardrobe_items),
            occasion=resolved_occasion,
            style=resolved_style,
            season=resolved_season,
            locale=locale,
            reasoning_summary=(
                fashion_reasoning.short_explanation if fashion_reasoning is not None else None
            ),
            excluded_colors=(
                outfit_refinement.excluded_colors
                if isinstance(outfit_refinement, OutfitRefinementContext)
                else ()
            ),
            refinement_kind=refinement_kind,
        )

        items_by_id = {item.id: item for item in wardrobe_context.wardrobe_items}
        item_snapshots: list[GeneratedOutfitItemSnapshot] = []
        seen: set[UUID] = set()
        for row in locked_outfit_items:
            raw_id = row.get("id")
            if not raw_id:
                continue
            try:
                item_id = UUID(str(raw_id))
            except ValueError:
                continue
            if item_id in seen:
                continue
            seen.add(item_id)
            wardrobe_item = items_by_id.get(item_id)
            item_snapshots.append(
                GeneratedOutfitItemSnapshot(
                    id=item_id,
                    name=str(row.get("name") or getattr(wardrobe_item, "name", "") or ""),
                    category=row.get("category")
                    or row.get("category_name")
                    or getattr(wardrobe_item, "category", None)
                    or getattr(wardrobe_item, "category_name", None),
                    image_path=row.get("image_path") or getattr(wardrobe_item, "image_path", None),
                    image_crop=getattr(wardrobe_item, "image_crop", None),
                    color=row.get("color") or getattr(wardrobe_item, "color", None),
                )
            )
        for item_id in locked_item_ids:
            if item_id in seen:
                continue
            wardrobe_item = items_by_id.get(item_id)
            if wardrobe_item is None:
                continue
            seen.add(item_id)
            item_snapshots.append(
                GeneratedOutfitItemSnapshot(
                    id=item_id,
                    name=wardrobe_item.name,
                    category=getattr(wardrobe_item, "category", None)
                    or getattr(wardrobe_item, "category_name", None),
                    image_path=getattr(wardrobe_item, "image_path", None),
                    image_crop=getattr(wardrobe_item, "image_crop", None),
                    color=getattr(wardrobe_item, "color", None),
                )
            )

        generated_outfit = structured_response.generated_outfit.model_copy(
            update={
                "item_ids": list(locked_item_ids),
                "name": metadata["name"],
                "dominant_palette": metadata["dominant_palette"],
                "style_family": metadata["style_family"],
                "style_label": metadata["style_family"],
                "stylist_notes": metadata["stylist_notes"],
                "occasion": structured_response.generated_outfit.occasion or resolved_occasion,
                "reasoning_summary": (
                    structured_response.generated_outfit.reasoning_summary
                    or metadata["stylist_notes"]
                ),
                "items": item_snapshots,
            }
        )
        if should_replace_outfit_caption(assistant_message, locale=locale) or bool(
            locked_outfit_items
        ):
            polished_message = build_outfit_caption(
                locked_outfit_items,
                occasion=resolved_occasion,
                locale=locale,
                taste=_taste_for_caption(wardrobe_context),
            )
        else:
            from app.ai.persona.message_polisher import maybe_append_outfit_closing

            polished_message = maybe_append_outfit_closing(
                assistant_message,
                seed=conversation_seed,
            )
        style_note = self._evaluate_style_outfit_fit(
            item_ids=locked_item_ids,
            resolved_style=resolved_style,
            wardrobe_context=wardrobe_context,
        )
        if style_note and not should_replace_outfit_caption(assistant_message, locale=locale):
            polished_message = f"{polished_message.rstrip()} {style_note}".strip()
            generated_outfit = generated_outfit.model_copy(
                update={
                    "reasoning_summary": (
                        f"{generated_outfit.reasoning_summary} {style_note}".strip()
                        if generated_outfit.reasoning_summary
                        else style_note
                    ),
                }
            )
        return (
            structured_response.model_copy(update={"generated_outfit": generated_outfit}),
            polished_message,
        )

    @staticmethod
    def _apply_response_contract(
        text: str,
        *,
        language: str | None,
        response_type: str,
        has_outfit_ids: bool,
    ) -> str:
        from app.ai.services.response_contracts import (
            classify_assistant_failure,
            localized_semantic_failure,
        )

        reason = classify_assistant_failure(
            text,
            expected_language=language,
            response_type=response_type,
            has_outfit_ids=has_outfit_ids,
        )
        if reason is None:
            return text
        logger.info("adelle_response_contract_replaced reason=%s", reason)
        if has_outfit_ids:
            if (language or "he") == "en":
                return "I put together a grounded look from your wardrobe with the pieces shown below."
            return "הרכבתי לך לוק מהארון שלך עם הפריטים שמופיעים כאן."
        return localized_semantic_failure(language)

    @staticmethod
    def _repair_locale_taxonomy_leaks(
        text: str,
        *,
        wardrobe_context: WardrobeContext,
        locale: str | None,
        has_outfit_ids: bool,
    ) -> str:
        from app.ai.garment_display import (
            has_hebrew_taxonomy_leak,
            replace_hebrew_taxonomy_leaks,
        )

        if not (locale or "").strip().lower().replace("_", "-").startswith("he"):
            return text
        items = [
            *wardrobe_context.wardrobe_items,
            *wardrobe_context.favorite_items,
            *wardrobe_context.recently_added,
        ]
        repaired, changed = replace_hebrew_taxonomy_leaks(text, items=items, locale=locale)
        if changed and not has_hebrew_taxonomy_leak(repaired):
            return repaired
        if has_hebrew_taxonomy_leak(repaired):
            if has_outfit_ids:
                return "הרכבתי לך לוק מהארון שלך עם הפריטים שמופיעים כאן."
            return "אני כאן ואשמח לעזור לך לבחור לוק מדויק מהארון."
        return repaired

    def _attach_conversation_metadata(
        self,
        structured_response: AdelleStructuredResponse,
        *,
        intent: AdelleIntent,
        clarification_field: str | None = None,
    ) -> AdelleStructuredResponse:
        """Attach intent-aware follow-up chips to a structured response."""
        from app.ai.services.intent_follow_up_suggestions import follow_up_suggestions_for_intent

        field = clarification_field or structured_response.clarification_field
        suggestions = follow_up_suggestions_for_intent(intent, clarification_field=field)
        updates: dict[str, object] = {
            "active_intent": structured_response.active_intent or intent.value,
            "clarification_field": field,
            "follow_up_suggestions": suggestions or structured_response.follow_up_suggestions,
        }
        resolution = getattr(self, "_last_language_resolution", None)
        if resolution is not None:
            updates.update(resolution.as_dict())
        return structured_response.model_copy(update=updates)

    @staticmethod
    def _to_message_response(message: object) -> MessageResponse:
        from app.ai.schemas.structured_response import AdelleStructuredResponse
        from app.models.ai_message import AIMessage

        assert isinstance(message, AIMessage)
        structured_payload = None
        if message.structured_payload is not None:
            structured_payload = AdelleStructuredResponse.model_validate(message.structured_payload)
        return MessageResponse(
            id=message.id,
            role=message.role,
            content=message.content,
            structured_payload=structured_payload,
            created_at=message.created_at,
        )

    def _developer_debug_trace(
        self,
        payload: MessageCreateRequest,
        extra: dict[str, object] | None = None,
    ) -> dict[str, object] | None:
        if not payload.developer_mode:
            return None
        last_call = getattr(self._llm_gateway, "last_call", None)
        trace: dict[str, object] = {"ollama": last_call}
        if extra:
            trace.update(extra)
        return trace

    @staticmethod
    def _finish_pipeline_response(
        response: SendMessageResponse,
        timing: PipelineTimingTracker,
    ) -> SendMessageResponse:
        """Emit stage timing and return the pipeline response."""
        from app.ai.generation_once import publish_current_generation

        timing.mark("pipeline_finished")
        timing.log_summary(
            intent=response.intent.value,
            intent_source=response.intent_source,
        )
        publish_current_generation(response)
        return response

    def _log_completion(
        self,
        *,
        conversation_id: UUID,
        intent: AdelleIntent,
        intent_source: str,
        latency_ms: int,
        validation_repaired: bool,
        validation_errors: list[str],
        retrieved_documents: int = 0,
    ) -> None:
        extra: dict[str, Any] = {
            "conversation_id": str(conversation_id),
            "intent": intent.value,
            "intent_source": intent_source,
            "latency_ms": latency_ms,
            "model": self._config.model_name,
            "validation_repaired": validation_repaired,
            "retrieved_documents": retrieved_documents,
        }
        if validation_repaired:
            extra["validation_error_count"] = len(validation_errors)
        logger.info("adelle_message_completed", extra=extra)
