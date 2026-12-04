from app.ai.services.hebrew_outfit_caption import (
    build_english_outfit_caption,
    build_hebrew_outfit_caption,
    is_garbled_hebrew,
    should_replace_outfit_caption,
)


def test_garbled_hebrew_markers_are_detected() -> None:
    assert is_garbled_hebrew("אני רוצה לראות את הלוק שאני בלנית ׳הןם. בלנית ׳הןם")
    assert not is_garbled_hebrew("בחרתי עבורך לוק מושלם מהארון.")


def test_hebrew_caption_includes_item_names() -> None:
    caption = build_hebrew_outfit_caption(
        (
            {"name": "שמלה ורודה"},
            {"name": "ז'קט נקודות"},
            {"name": "עקבים אדומים"},
        )
    )
    assert "שמלה ורודה" in caption
    assert "עקבים אדומים" in caption
    assert "הלכתי על" in caption


def test_english_caption_is_fluent() -> None:
    caption = build_english_outfit_caption(
        (
            {"name": "flower shirt"},
            {"name": "dot skirt"},
            {"name": "gold bag"},
        ),
        occasion="wedding",
    )
    assert "flower shirt" in caption
    assert "dot skirt" in caption
    assert "gold bag" in caption
    assert "wedding" in caption
    assert "I went with" in caption
    assert "לwedding" not in caption


def test_hebrew_locale_replaces_llm_caption() -> None:
    assert should_replace_outfit_caption("I'd go with this look.", locale="he")
    assert should_replace_outfit_caption("", locale="en")
    assert not should_replace_outfit_caption("I'd go with this look.", locale="en")
    assert should_replace_outfit_caption("בחרתי עבורך לוק לwedding", locale="en")


def test_hebrew_caption_uses_taste_without_listing_it() -> None:
    caption = build_hebrew_outfit_caption(
        ({"name": "Navy blazer", "color": "navy"}, {"name": "Cream trousers", "color": "cream"}),
        occasion="dinner",
        taste={"colors": ["navy"], "avoid_shoes": ["heels"]},
    )
    assert "Navy blazer" in caption
    assert "לערב" in caption
    assert "נייבי" in caption
    assert "avoid_shoes" not in caption
    assert str({"colors": ["navy"]}) not in caption


def test_today_and_work_build_without_a_follow_up_question() -> None:
    from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
    from app.ai.schemas.intent import AdelleIntent
    from app.ai.schemas.message import MessageCreateRequest
    from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary

    evaluator = OutfitReadinessEvaluator()
    context = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=8),
    )
    today = evaluator.evaluate(
        message="מה ללבוש היום",
        payload=MessageCreateRequest(content="מה ללבוש היום", locale="he"),
        wardrobe_context=context,
    )
    work = evaluator.evaluate(
        message="What should I wear to work?",
        payload=MessageCreateRequest(content="What should I wear to work?"),
        wardrobe_context=context,
    )
    assert today.is_ready is True
    assert today.clarification_question is None
    assert work.is_ready is True
    assert work.occasion == "work"
