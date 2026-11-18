"""Rule-based intent detection for Adèle."""

from typing import Protocol

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.intent_detection import IntentDetectionRequest, IntentDetectionResult
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata
from app.ai.recommendation.outfit_intent_patterns import (
    is_outfit_generation_request,
    is_style_knowledge_question,
)


class IntentDetector(Protocol):
    """Contract for intent detection strategies."""

    def detect(self, request: IntentDetectionRequest) -> IntentDetectionResult:
        """Determine the routing intent for a user message."""


class RuleBasedIntentDetector:
    """Deterministic intent detector using explicit hints and keyword rules."""

    _WARDROBE_ANALYSIS_PHRASES: tuple[str, ...] = (
        "analyze my wardrobe",
        "wardrobe analysis",
        "analyze wardrobe",
        "how many",
        "categories do i",
        "categories are missing",
        "missing categories",
        "underrepresented",
        "rarely used",
        "too many black",
        "what do i own",
        "wardrobe balance",
        "category breakdown",
    )
    _SHOPPING_PHRASES: tuple[str, ...] = (
        "recommend purchase",
        "shopping recommendation",
        "what should i buy",
        "should i buy",
        "need to buy",
        "worth buying",
        "shopping list",
        "purchase recommendation",
        "wardrobe gap",
        "when shopping",
    )
    _ITEM_EVALUATION_PHRASES: tuple[str, ...] = (
        "evaluate how a new",
        "evaluate this item",
        "rate this item",
        "analyze this item",
        "fit my wardrobe",
        "new clothing item",
        "uploaded item",
        "does this item",
        "worth adding",
    )
    _STYLE_QUESTION_PHRASES: tuple[str, ...] = (
        "does ",
        " work with ",
        "can i wear",
        "should i tuck",
        "what shoes",
        "match with",
        "go with",
        "pair with",
    )

    def detect(self, request: IntentDetectionRequest) -> IntentDetectionResult:
        """Detect intent using explicit hints, metadata, and keyword rules."""
        explicit_intent = request.explicit_intent
        if explicit_intent is not None:
            return IntentDetectionResult(
                intent=explicit_intent,
                source="explicit",
            )

        if request.item_metadata is not None:
            return IntentDetectionResult(
                intent=AdelleIntent.ITEM_EVALUATION,
                source="item_metadata",
            )

        normalized_message = request.message.strip().lower()
        detected_intent = self._detect_from_message(normalized_message)
        return IntentDetectionResult(
            intent=detected_intent,
            source="message_rules",
        )

    def _detect_from_message(self, message: str) -> AdelleIntent:
        from app.ai.recommendation.outfit_refinement import is_outfit_refinement_request
        from app.ai.recommendation.outfit_completion import is_outfit_completion_message

        if self._contains_any(message, self._WARDROBE_ANALYSIS_PHRASES):
            return AdelleIntent.WARDROBE_ANALYSIS
        if is_outfit_generation_request(message):
            return AdelleIntent.OUTFIT_RECOMMENDATION
        if is_outfit_refinement_request(message):
            return AdelleIntent.OUTFIT_RECOMMENDATION
        if is_style_knowledge_question(message):
            return AdelleIntent.STYLE_QUESTION
        if is_outfit_completion_message(message):
            return AdelleIntent.OUTFIT_RECOMMENDATION
        if self._contains_any(message, self._WARDROBE_ANALYSIS_PHRASES):
            return AdelleIntent.WARDROBE_ANALYSIS
        if self._contains_any(message, self._SHOPPING_PHRASES):
            return AdelleIntent.SHOPPING_RECOMMENDATION
        if self._contains_any(message, self._ITEM_EVALUATION_PHRASES):
            return AdelleIntent.ITEM_EVALUATION
        if self._contains_any(message, self._STYLE_QUESTION_PHRASES):
            return AdelleIntent.STYLE_QUESTION
        return AdelleIntent.STYLE_QUESTION

    @staticmethod
    def _contains_any(message: str, phrases: tuple[str, ...]) -> bool:
        return any(phrase in message for phrase in phrases)


def build_intent_detection_request(
    *,
    message: str,
    explicit_intent: AdelleIntent | str | None = None,
    item_metadata: ItemEvaluationMetadata | None = None,
) -> IntentDetectionRequest:
    """Create a validated intent detection request from client inputs."""
    parsed_intent = AdelleIntent.from_optional_value(explicit_intent)
    return IntentDetectionRequest(
        message=message,
        explicit_intent=parsed_intent,
        item_metadata=item_metadata,
    )
