"""Central response language + English school outfit regressions."""

from uuid import uuid4

from app.ai.providers.fashion import FashionHardConstraints, FashionPlanRequest
from app.ai.providers.fashion_deterministic import DeterministicFashionProvider
from app.ai.recommendation.outfit_follow_up import FollowUpKind, classify_outfit_follow_up
from app.ai.recommendation.outfit_intent_patterns import is_outfit_generation_request
from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.recommendation.outfit_refinement import (
    contextual_slot_fragment,
    is_outfit_refinement_request,
    parse_outfit_refinement,
)
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.intent_detection import IntentDetectionRequest
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import (
    ConversationHistoryEntry,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.services.intent_detector import RuleBasedIntentDetector
from app.ai.services.response_contracts import classify_assistant_failure
from app.ai.services.response_language import (
    detect_message_language,
    language_mismatch,
    resolve_response_language,
)
from app.ai.services.adelle_service import infer_response_locale
from app.ai.styling.styling_context import StylingContext
from app.ai.styling.style_question import classify_style_question


SCHOOL_EN = (
    "Build me an outfit for school.",
    "Build me a look for school.",
    "What should I wear to school?",
    "Pick an outfit for school.",
    "I need an outfit for school tomorrow.",
    "Give me a casual school outfit.",
    "Can you style me for school?",
    "School outfit please.",
)


def _wardrobe() -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=8),
    )


def test_app_locale_is_used_when_message_has_no_letters() -> None:
    resolution = resolve_response_language(content="🙂", ui_locale="en")
    assert resolution.ui_locale == "en"
    assert resolution.detected_message_language is None
    assert resolution.resolved_response_language == "en"
    assert resolution.composer_language == "en"
    assert resolution.conversation_language == "en"


def test_app_locale_overrides_clear_message_language() -> None:
    he_in_en_app = resolve_response_language(content="תבני לי לוק", ui_locale="en")
    en_in_he_app = resolve_response_language(content="Build me an outfit", ui_locale="he")
    assert he_in_en_app.resolved_response_language == "en"
    assert en_in_he_app.resolved_response_language == "he"


def test_outfit_refinement_contract_rejects_unrelated_hebrew_prose() -> None:
    assert (
        classify_assistant_failure(
            "אני רוצה לראות כלי פינה.",
            expected_language="he",
            response_type="outfit_refinement",
            has_outfit_ids=False,
        )
        == "missing_required_outfit"
    )


def test_outfit_refinement_contract_rejects_unrelated_hebrew_even_with_outfit_ids() -> None:
    assert (
        classify_assistant_failure(
            "אני רוצה לראות כלי פינה.",
            expected_language="he",
            response_type="outfit_refinement",
            has_outfit_ids=True,
        )
        == "missing_required_outfit"
    )


def test_wardrobe_hebrew_names_do_not_force_hebrew_reply() -> None:
    assert detect_message_language("Build me an outfit for school.") == "en"
    mixed = "Build a look with the navy blazer"
    assert detect_message_language(mixed) == "en"
    resolution = resolve_response_language(
        content="Build me an outfit for school.",
        ui_locale="en",
        conversation_language="he",
    )
    assert resolution.resolved_response_language == "en"


def test_language_matrix_ui_and_message() -> None:
    cases = (
        ("en", "Build me an outfit for school.", "en"),
        ("he", "תבני לי לוק לבית ספר", "he"),
        ("en", "תבני לי לוק לבית ספר", "en"),
        ("he", "Build me an outfit for school.", "he"),
        ("en", "👌", "en"),
        ("he", "👌", "he"),
    )
    for ui, message, expected in cases:
        resolved = resolve_response_language(content=message, ui_locale=ui)
        assert resolved.resolved_response_language == expected, (ui, message)


def test_language_mismatch_allows_brand_names() -> None:
    english = "This navy look works for school with the Zara blazer and the חולצה."
    assert language_mismatch(english, "en") is False
    hebrew_body = "הכנתי לוק יומיומי לבית ספר מהארון שלך עם חולצה כחולה ומכנסיים."
    assert language_mismatch(hebrew_body, "en") is True
    assert language_mismatch(english, "he") is True


def test_english_school_requests_are_outfit_actions() -> None:
    detector = RuleBasedIntentDetector()
    evaluator = OutfitReadinessEvaluator()
    for message in SCHOOL_EN:
        assert is_outfit_generation_request(message), message
        result = detector.detect(IntentDetectionRequest(message=message))
        assert result.intent == AdelleIntent.OUTFIT_RECOMMENDATION, message
        readiness = evaluator.evaluate(
            message=message,
            payload=MessageCreateRequest(content=message, locale="en"),
            wardrobe_context=_wardrobe(),
        )
        assert readiness.is_ready, message
        assert readiness.occasion == "school", message
        assert readiness.clarification_question is None, message
        assert infer_response_locale(MessageCreateRequest(content=message, locale="en")) == "en"


def test_style_question_language_follows_resolver_not_wardrobe_script() -> None:
    plan = classify_style_question("What colors work with red?", locale="en")
    assert plan.response_language == "en"
    plan_he = classify_style_question("What colors work with red?", locale="he")
    assert plan_he.response_language == "he"


def test_hebrew_shirt_fragment_is_slot_follow_up() -> None:
    assert contextual_slot_fragment("חולצה") == "top"
    assert contextual_slot_fragment("תיק אחר") == "bag"
    assert is_outfit_refinement_request("חולצה") is False
    top_id = uuid4()
    shoe_id = uuid4()
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="Here is your look.",
            outfit_generated=True,
            generated_outfit_item_ids=[top_id, shoe_id],
        )
    ]
    items = [
        WardrobeItemContext(id=top_id, name="חולצה כחולה", category="Tops", color="blue", tags=[]),
        WardrobeItemContext(id=shoe_id, name="Loafers", category="Shoes", color="black", tags=[]),
    ]
    follow_up = classify_outfit_follow_up(
        "חולצה",
        active_outfit=None,
        history=history,
        wardrobe_items=items,
    )
    assert follow_up.kind == FollowUpKind.REPLACE_SLOT
    refinement = parse_outfit_refinement("החליפי חולצה", history=history, wardrobe_items=items)
    assert refinement is not None
    assert "top" in refinement.target_slots


def test_gibberish_class_is_not_a_phrase_blacklist() -> None:
    garbage = "חולצה, 3-4 סנטימטרים, 2-3 קונפיגורט."
    assert classify_assistant_failure(
        garbage,
        expected_language="he",
        response_type="text",
    ) in {"malformed_output", "unsupported_specificity"}
    leak = "Selected from ranked wardrobe candidates."
    assert classify_assistant_failure(leak, expected_language="en", response_type="outfit", has_outfit_ids=True) == (
        "malformed_output"
    )


def test_deterministic_fashion_copy_is_localized() -> None:
    item_id = uuid4()
    request = FashionPlanRequest(
        styling_context=StylingContext(occasion="school", locale="en"),
        hard_constraints=FashionHardConstraints(),
        candidate_outfit_ids=[[item_id]],
        response_language="en",
        user_intent="Build me an outfit for school.",
    )
    plan = DeterministicFashionProvider().compose(request)
    assert "ranked wardrobe candidates" not in plan.explanation.lower()
    assert "Chosen from your wardrobe for this occasion." not in plan.explanation
    assert "School" in plan.explanation
    assert "formality" in plan.explanation


def test_infer_response_locale_iphone_school_regression() -> None:
    payload = MessageCreateRequest(content="Build me an outfit for school.", locale="en")
    assert infer_response_locale(payload) == "en"
