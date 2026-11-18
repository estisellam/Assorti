"""Hebrew/English outfit intent routing and occasion extraction."""

from app.ai.recommendation.outfit_intent_patterns import (
    is_outfit_generation_request,
    is_style_knowledge_question,
    is_vague_outfit_generation_request,
)
from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.recommendation.outfit_request_state import (
    extract_activity,
    extract_free_text_occasion,
)
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.intent_detection import IntentDetectionRequest
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary
from app.ai.services.adelle_service import infer_response_locale
from app.ai.services.intent_detector import RuleBasedIntentDetector
from app.ai.persona.expressions import first_name_from_display_name, personalize_with_name


def _wardrobe() -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=8),
    )


OUTFIT_HEBREW = [
    "היי אדל תבני לי לוק נועד למסיבת בנות",
    "תבני לי לוק למסיבת בנות",
    "אני צריכה לוק למסיבת בנות",
    "מה ללבוש למסיבת בנות?",
    "תבחרי לי בגדים למסיבה",
    "אני יוצאת עם חברות הערב תבני לי משהו",
    "בא לי לוק יפה לערב עם חברות",
    "תעשי לי אאוטפיט להיום",
    "בנה לי לוק להיום",
    "תתאימי לי לוק לאירוע",
    "באלי לוק למסיבה",
    "תבני לי משו לערב",
    "אדל תעשי לי לוק",
    "לוק למסיבה",
    "משהו יפה להיום",
    "לוק לעבודה",
    "משהו אלגנטי אבל נוח",
    "תבני לי לוק לבית ספר",
    "תלבישי אותי לבית ספר",
]

OUTFIT_ENGLISH = [
    "Build me an outfit for a girls night",
    "I need an outfit for tonight",
    "What should I wear to a girls night?",
    "Pick an outfit for me",
    "Style me for tonight",
    "Build me an outfit for today",
    "Style me for a girls' night",
    "I'm going out with friends tonight. What should I wear?",
    "Something elegant but comfortable",
    "Outfit for the office",
    "Build me an outfit for school.",
    "Build me a look for school.",
    "What should I wear to school?",
    "Pick an outfit for school.",
    "I need an outfit for school tomorrow.",
    "Give me a casual school outfit.",
    "Can you style me for school?",
    "School outfit please.",
]

STYLE_QUESTIONS = [
    "איזה צבע מתאים לאדום?",
    "מה ההבדל בין smart casual ל-formal?",
    "האם חצאית שחורה מתאימה לחולצה ורודה?",
    "מה מתאים לחולצה אדומה?",
    "מה ההבדל בין קז'ואל לסמארט קז'ואל?",
    "What colors work with red?",
    "What's the difference between casual and smart casual?",
    "Does navy work with beige?",
]


def test_real_iphone_hebrew_sentence_is_outfit_request() -> None:
    detector = RuleBasedIntentDetector()
    message = "היי אדל תבני לי לוק נועד למסיבת בנות"
    result = detector.detect(IntentDetectionRequest(message=message))
    assert is_outfit_generation_request(message)
    assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION
    assert is_vague_outfit_generation_request(message) is False
    readiness = OutfitReadinessEvaluator().evaluate(
        message=message,
        payload=MessageCreateRequest(content=message, locale="he"),
        wardrobe_context=_wardrobe(),
    )
    assert readiness.is_ready is True
    assert readiness.occasion == "party"
    assert readiness.free_text_occasion == "מסיבת בנות"
    assert readiness.activity == "girls_night"
    assert readiness.clarification_question is None


def test_hebrew_outfit_phrases_route_to_generation() -> None:
    detector = RuleBasedIntentDetector()
    for message in OUTFIT_HEBREW:
        assert is_outfit_generation_request(message), message
        result = detector.detect(IntentDetectionRequest(message=message))
        assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION, message


def test_english_outfit_phrases_route_to_generation() -> None:
    detector = RuleBasedIntentDetector()
    for message in OUTFIT_ENGLISH:
        assert is_outfit_generation_request(message), message
        result = detector.detect(IntentDetectionRequest(message=message))
        assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION, message


def test_style_questions_are_not_outfit_requests() -> None:
    detector = RuleBasedIntentDetector()
    for message in STYLE_QUESTIONS:
        assert is_style_knowledge_question(message) or not is_outfit_generation_request(message), message
        result = detector.detect(IntentDetectionRequest(message=message))
        assert result.intent == AdelleIntent.STYLE_QUESTION, message


def test_girls_night_free_text_is_preserved() -> None:
    assert extract_free_text_occasion("Style me for a girls' night") == "girls night"
    assert extract_activity("תבני לי לוק למסיבת בנות") == "girls_night"


def test_response_locale_obeys_current_english_product_policy() -> None:
    he_msg = MessageCreateRequest(content="תבני לי לוק למסיבת בנות", locale="he")
    en_msg = MessageCreateRequest(content="Build me an outfit for today", locale="en")
    he_app_en_msg = MessageCreateRequest(content="Build me an outfit for today", locale="he")
    en_app_he_msg = MessageCreateRequest(content="תבני לי לוק", locale="en")
    assert infer_response_locale(he_msg) == "en"
    assert infer_response_locale(en_msg) == "en"
    assert infer_response_locale(he_app_en_msg) == "en"
    assert infer_response_locale(en_app_he_msg) == "en"


def test_garbled_hebrew_is_detected_and_style_fallback_is_grammatical() -> None:
    from app.ai.services.hebrew_outfit_caption import is_garbled_hebrew
    from app.ai.services.hebrew_style_answer import hebrew_style_fallback

    garbage = "אע לת בין קז'ואל, פידמ בטגטת אדחות אבל פידמ אדךטן?"
    assert is_garbled_hebrew(garbage) is True
    answer = hebrew_style_fallback("מה ההבדל בין קז'ואל לסמארט קז'ואל?")
    assert is_garbled_hebrew(answer) is False
    assert "קז" in answer


def test_hebrew_style_question_prompt_does_not_require_outfit_ids() -> None:
    from app.ai.prompts.registry import PromptRegistry
    from app.ai.schemas.intent import AdelleIntent

    system_message = PromptRegistry().build_system_message(
        AdelleIntent.STYLE_QUESTION,
        locale="he",
    )
    assert "recommended_item_ids must be []" in system_message
    assert "אבנה לך לוק רך לחתונה" not in system_message


def test_truncated_name_is_never_appended() -> None:
    assert first_name_from_display_name("st") is None
    assert first_name_from_display_name("Stylist") is None
    question = "I'd love to. What are we dressing for today?"
    for index in range(20):
        assert "st?" not in personalize_with_name(question, "st", f"seed-{index}")
    hebrew_q = "למה אנחנו מתלבשות?"
    for index in range(20):
        assert "Live" not in personalize_with_name(hebrew_q, "Live QA", f"seed-{index}")


def test_hebrew_follow_ups_are_outfit_refinements() -> None:
    from app.ai.recommendation.outfit_refinement import is_outfit_refinement_request

    detector = RuleBasedIntentDetector()
    for message in (
        "יותר נועז",
        "תחליפי רק את הנעליים",
        "החליפי חולצה",
        "תחליפי חולצה",
        "בלי עקבים",
        "תני לי עוד אחד",
        "יותר אלגנטי",
        "יותר קז'ואל",
        "עוד לוק",
    ):
        assert is_outfit_refinement_request(message), message
        result = detector.detect(IntentDetectionRequest(message=message))
        assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION, message


def test_work_and_elegant_requests_are_ready() -> None:
    evaluator = OutfitReadinessEvaluator()
    work = evaluator.evaluate(
        message="לוק לעבודה",
        payload=MessageCreateRequest(content="לוק לעבודה", locale="he"),
        wardrobe_context=_wardrobe(),
    )
    assert work.is_ready is True
    assert work.occasion == "work"
    elegant = evaluator.evaluate(
        message="משהו אלגנטי אבל נוח",
        payload=MessageCreateRequest(content="משהו אלגנטי אבל נוח", locale="he"),
        wardrobe_context=_wardrobe(),
    )
    assert elegant.is_ready is True
    assert elegant.occasion in {"casual", "work", "evening"}


def test_must_include_is_ready_without_named_occasion() -> None:
    from uuid import uuid4

    payload = MessageCreateRequest(
        content="בני לי לוק עם הפריט",
        locale="he",
        must_include_item_ids=[uuid4()],
    )
    readiness = OutfitReadinessEvaluator().evaluate(
        message=payload.content,
        payload=payload,
        wardrobe_context=_wardrobe(),
    )
    assert readiness.is_ready is True
    assert readiness.clarification_question is None
