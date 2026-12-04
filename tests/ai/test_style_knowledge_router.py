"""Style-question routing: knowledge vs LLM vs wardrobe advisor."""

from uuid import uuid4

from app.ai.gateway.exceptions import LLMCancelledError
from app.ai.schemas.message import MessageCreateRequest
from app.ai.streaming import AdelleStreamEvent, format_sse
from app.ai.styling.knowledge_composer import compose_grounded_style_answer
from app.ai.styling.style_question import StyleAnswerPath, StyleQuestionType, classify_style_question

pytest_plugins = ["tests.ai.test_adelle_service"]


def test_classifies_general_color_as_knowledge() -> None:
    plan = classify_style_question("What colors work with red?")
    assert plan.question_type == StyleQuestionType.COLOR_KNOWLEDGE
    assert plan.answer_path == StyleAnswerPath.KNOWLEDGE
    assert plan.requires_llm is False
    assert plan.response_language == "en"


def test_classifies_hebrew_dress_code_as_knowledge() -> None:
    plan = classify_style_question("מה ההבדל בין קז'ואל לסמארט קז'ואל?")
    assert plan.question_type == StyleQuestionType.DRESS_CODE
    assert plan.requires_llm is False
    assert plan.response_language == "he"


def test_wardrobe_tradeoff_requires_llm() -> None:
    plan = classify_style_question(
        "מה יותר מתאים למסיבת ערב, הסניקרס האדומות שלי או הנעליים השחורות?"
    )
    assert plan.answer_path == StyleAnswerPath.LLM
    assert plan.requires_wardrobe is True


def test_evening_follow_up_stays_on_color_topic() -> None:
    from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

    history = [
        ConversationHistoryEntry(role="user", content="איזה צבעים מתאימים לאדום?"),
        ConversationHistoryEntry(role="assistant", content="עם אדום עובדים שחור ונייבי."),
        ConversationHistoryEntry(role="user", content="ומה עם ורוד?"),
        ConversationHistoryEntry(role="assistant", content="עם ורוד עובדים נייבי ואפור."),
    ]
    plan = classify_style_question("ואם זה למסיבת ערב?", history=history)
    assert plan.question_type == StyleQuestionType.COLOR_KNOWLEDGE
    answer = compose_grounded_style_answer(
        "ואם זה למסיבת ערב?",
        plan,
        previous_message="ומה עם ורוד?",
    )
    assert answer is not None
    assert "pink" not in answer.text.lower()
    assert "ערב" in answer.text


def test_outfit_explanation_localizes_hebrew_colors() -> None:
    from app.ai.styling.knowledge_composer import compose_outfit_explanation

    answer = compose_outfit_explanation(
        [
            {"name": "שמלה ורודה", "color": "pink"},
            {"name": "נעליים אדומות", "color": "red"},
        ],
        language="he",
    )
    assert "pink" not in answer.text.lower()
    assert "ורוד" in answer.text
    assert "אדום" in answer.text


def test_uma_im_follow_up_stays_on_color_topic() -> None:
    from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

    history = [
        ConversationHistoryEntry(role="user", content="איזה צבעים מתאימים לאדום?"),
        ConversationHistoryEntry(role="assistant", content="עם אדום עובדים שחור."),
        ConversationHistoryEntry(role="user", content="ומה עם ורוד?"),
        ConversationHistoryEntry(role="assistant", content="עם ורוד עובדים נייבי."),
    ]
    plan = classify_style_question("ומה אם זה לאירוע בערב?", history=history)
    assert plan.question_type == StyleQuestionType.COLOR_KNOWLEDGE
    assert plan.follow_up is True
    answer = compose_grounded_style_answer(
        "ומה אם זה לאירוע בערב?",
        plan,
        previous_message="ומה עם ורוד?",
    )
    assert answer is not None
    assert "ערב" in answer.text
    assert "pink" not in answer.text.lower()


def test_sneakers_follow_up_after_jeans_stays_advice() -> None:
    from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

    history = [
        ConversationHistoryEntry(role="user", content="איך להפוך ג'ינס ליותר אלגנטי?"),
        ConversationHistoryEntry(role="assistant", content="שטיפה כהה ונעל מלוטשת."),
    ]
    plan = classify_style_question("ומה עם סניקרס?", history=history)
    assert plan.question_type == StyleQuestionType.GENERAL_ADVICE
    answer = compose_grounded_style_answer(
        "ומה עם סניקרס?",
        plan,
        previous_message="איך להפוך ג'ינס ליותר אלגנטי?",
    )
    assert answer is not None
    assert "סניקר" in answer.text


def test_elegant_dress_follow_up_after_sneaker_compat() -> None:
    from app.ai.schemas.wardrobe_context import ConversationHistoryEntry

    history = [
        ConversationHistoryEntry(role="user", content="האם נעלי ספורט מתאימות לשמלה?"),
        ConversationHistoryEntry(role="assistant", content="כן בקז'ואל."),
    ]
    plan = classify_style_question("ומה אם זו שמלה אלגנטית?", history=history)
    assert plan.question_type == StyleQuestionType.COMPATIBILITY
    answer = compose_grounded_style_answer(
        "ומה אם זו שמלה אלגנטית?",
        plan,
        previous_message="האם נעלי ספורט מתאימות לשמלה?",
    )
    assert answer is not None
    assert "אלגנט" in answer.text


def test_english_jeans_elegant_is_style_knowledge() -> None:
    from app.ai.recommendation.outfit_intent_patterns import is_outfit_generation_request

    assert is_outfit_generation_request("How can I make jeans look more elegant?") is False
    plan = classify_style_question("How can I make jeans look more elegant?")
    assert plan.question_type == StyleQuestionType.GENERAL_ADVICE
    assert plan.requires_llm is False


def test_grounded_hebrew_dress_code_does_not_leak_english_shoes() -> None:
    plan = classify_style_question("מה ההבדל בין קז'ואל לסמארט קז'ואל?")
    answer = compose_grounded_style_answer("מה ההבדל בין קז'ואל לסמארט קז'ואל?", plan)
    assert answer is not None
    assert "Loafers" not in answer.text
    assert "evening" not in answer.text.lower()
    assert "סמארט" in answer.text


def test_general_color_question_skips_llm_and_wardrobe_advisor(
    adelle_service,
    seeded_user_and_item,
) -> None:
    user, item, conversation = seeded_user_and_item
    response = adelle_service.send_message(
        user,
        conversation.id,
        MessageCreateRequest(content="What colors work with red?"),
    )
    assert response.intent_source == "knowledge_answer"
    assert "navy tee" not in response.assistant_message.content.lower()
    assert item.name.lower() not in response.assistant_message.content.lower()
    adelle_service._llm_gateway.complete.assert_not_called()
    adelle_service._llm_gateway.stream.assert_not_called()


def test_hebrew_style_question_receives_english_knowledge_without_llm(adelle_service, seeded_user_and_item) -> None:
    user, _, conversation = seeded_user_and_item
    response = adelle_service.send_message(
        user,
        conversation.id,
        MessageCreateRequest(content="האם נעלי ספורט מתאימות לשמלה?"),
    )
    assert response.intent_source == "knowledge_answer"
    assert "sneakers" in response.assistant_message.content
    assert not any("\u0590" <= char <= "\u05ff" for char in response.assistant_message.content)
    adelle_service._llm_gateway.complete.assert_not_called()


def test_unowned_must_include_is_dropped(adelle_service, seeded_user_and_item) -> None:
    user, _, conversation = seeded_user_and_item
    foreign = uuid4()
    response = adelle_service.send_message(
        user,
        conversation.id,
        MessageCreateRequest(
            content="Build me an outfit for a party",
            must_include_item_ids=[foreign],
        ),
    )
    ids = response.structured_response.generated_outfit
    if ids is not None:
        assert foreign not in ids.item_ids
    assert str(foreign) not in response.assistant_message.content


def test_cancelled_stream_emits_cancelled_not_done(adelle_service, seeded_user_and_item) -> None:
    user, _, conversation = seeded_user_and_item
    adelle_service._llm_gateway.complete.side_effect = LLMCancelledError()
    adelle_service._llm_gateway.stream.side_effect = LLMCancelledError()
    events = list(
        adelle_service.stream_message(
            user,
            conversation.id,
            MessageCreateRequest(
                content="Should I follow the dress code or my instinct when they disagree at a black-tie dinner?",
                request_id="req-cancel-1",
            ),
        )
    )
    kinds = [event.kind for event in events]
    assert "cancelled" in kinds
    assert "done" not in kinds


def test_format_sse_cancelled_frame_is_not_done() -> None:
    frame = format_sse(AdelleStreamEvent(kind="cancelled", text="client_stop", request_id="abc"))
    assert frame.startswith(b"event: cancelled\n")
    assert b"client_stop" in frame
    assert not frame.startswith(b"event: done\n")


def test_color_answer_leads_with_the_client_taste() -> None:
    plan = classify_style_question("איזה צבעים מתאימים לאדום?", locale="he")
    answer = compose_grounded_style_answer(
        "איזה צבעים מתאימים לאדום?",
        plan,
        taste={"colors": ["navy", "cream"]},
    )
    assert answer is not None
    assert answer.text.index("נייבי") < answer.text.index("זהב")
