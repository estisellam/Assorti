"""Unit tests for Adèle intent detection."""

import pytest

from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.intent_detection import IntentDetectionRequest
from app.ai.schemas.item_evaluation import ItemEvaluationMetadata
from app.ai.services.intent_detector import RuleBasedIntentDetector, build_intent_detection_request


@pytest.fixture()
def detector() -> RuleBasedIntentDetector:
    """Provide a rule-based intent detector."""
    return RuleBasedIntentDetector()


def test_explicit_intent_overrides_message_rules(
    detector: RuleBasedIntentDetector,
) -> None:
    """Quick actions can force an intent regardless of message content."""
    result = detector.detect(
        IntentDetectionRequest(
            message="Analyze my wardrobe balance",
            explicit_intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        )
    )

    assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
    assert result.source == "explicit"


def test_item_metadata_forces_item_evaluation(
    detector: RuleBasedIntentDetector,
) -> None:
    """Attached item metadata always routes to item evaluation."""
    result = detector.detect(
        IntentDetectionRequest(
            message="What should I wear today?",
            item_metadata=ItemEvaluationMetadata(
                category="Blazers",
                color="Navy",
                description="Structured wool blazer",
            ),
        )
    )

    assert result.intent == AdelleIntent.ITEM_EVALUATION
    assert result.source == "item_metadata"


def test_detect_outfit_recommendation_from_message(
    detector: RuleBasedIntentDetector,
) -> None:
    """Outfit language is routed to outfit recommendation."""
    result = detector.detect(
        IntentDetectionRequest(message="What should I wear to the office today?")
    )

    assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
    assert result.source == "message_rules"


def test_detect_hebrew_outfit_recommendation_from_message(
    detector: RuleBasedIntentDetector,
) -> None:
    """Hebrew wear requests route to outfit recommendation."""
    result = detector.detect(IntentDetectionRequest(message="מה ללבוש מחר"))

    assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
    assert result.source == "message_rules"


def test_detect_wardrobe_analysis_from_message(
    detector: RuleBasedIntentDetector,
) -> None:
    """Wardrobe analysis questions use the analysis template."""
    result = detector.detect(
        IntentDetectionRequest(message="Which categories are missing from my wardrobe?")
    )

    assert result.intent == AdelleIntent.WARDROBE_ANALYSIS


def test_detect_shopping_recommendation_from_message(
    detector: RuleBasedIntentDetector,
) -> None:
    """Shopping language routes to shopping recommendations."""
    result = detector.detect(
        IntentDetectionRequest(message="What should I buy to improve my wardrobe?")
    )

    assert result.intent == AdelleIntent.SHOPPING_RECOMMENDATION


def test_detect_item_evaluation_from_message_without_metadata(
    detector: RuleBasedIntentDetector,
) -> None:
    """Item evaluation phrases route correctly even without metadata."""
    result = detector.detect(
        IntentDetectionRequest(message="Can you evaluate this item for my wardrobe?")
    )

    assert result.intent == AdelleIntent.ITEM_EVALUATION


def test_unknown_message_defaults_to_style_question(
    detector: RuleBasedIntentDetector,
) -> None:
    """Unmatched messages fall back to general style Q&A."""
    result = detector.detect(
        IntentDetectionRequest(message="Tell me something interesting about fashion.")
    )

    assert result.intent == AdelleIntent.STYLE_QUESTION
    assert result.source == "message_rules"


def test_detect_style_question_from_pairing_message(
    detector: RuleBasedIntentDetector,
) -> None:
    """Color pairing questions route to style Q&A."""
    result = detector.detect(
        IntentDetectionRequest(message="Does navy work with beige?")
    )

    assert result.intent == AdelleIntent.STYLE_QUESTION


@pytest.mark.parametrize(
    "message",
    [
        "Build a very attention-grabbing and colorful look.",
        "Build a colorful outfit.",
        "Create a bold look.",
        "I want an outfit for tonight.",
        "Style me.",
        "Give me a complete outfit.",
        "Build a luxury look.",
        "I want everyone to notice me.",
        "Build me an outfit color pink",
        "Build me a pink outfit.",
        "Create a black office outfit.",
        "Give me a beige summer look.",
        "I want something colorful.",
        "Style me using white.",
        "Build an elegant navy outfit.",
        "Match these clothes",
    ],
)
def test_outfit_generation_messages_route_to_outfit_pipeline(
    detector: RuleBasedIntentDetector,
    message: str,
) -> None:
    """Outfit-building language must never fall back to general fashion chat."""
    result = detector.detect(IntentDetectionRequest(message=message))
    assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
    assert result.source == "message_rules"


def test_refinement_phrases_route_to_outfit_pipeline(
    detector: RuleBasedIntentDetector,
) -> None:
    """Mood and slot refinements must not fall through to general style Q&A."""
    result = detector.detect(IntentDetectionRequest(message="Make it more casual."))
    assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
    assert result.source == "message_rules"


def test_detect_hebrew_quick_action_outfit_recommendation(
    detector: RuleBasedIntentDetector,
) -> None:
    """Mobile quick-action Hebrew copy must route to outfit generation."""
    result = detector.detect(IntentDetectionRequest(message="בנה לי לוק להיום"))

    assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
    assert result.source == "message_rules"


def test_build_intent_detection_request_parses_explicit_string() -> None:
    """Desktop quick actions may supply intent names as strings."""
    request = build_intent_detection_request(
        message="Help me shop",
        explicit_intent="shopping_recommendation",
    )

    assert request.explicit_intent == AdelleIntent.SHOPPING_RECOMMENDATION


def test_build_intent_detection_request_parses_build_outfit_alias() -> None:
    """Client aliases such as build_outfit map to outfit_recommendation."""
    request = build_intent_detection_request(
        message="Style me",
        explicit_intent="build_outfit",
    )

    assert request.explicit_intent == AdelleIntent.OUTFIT_RECOMMENDATION


def test_add_shoes_to_look_is_outfit_recommendation(
    detector: RuleBasedIntentDetector,
) -> None:
    result = detector.detect(IntentDetectionRequest(message="add shoes to this look"))
    assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
