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
    assert "מה דעתך" in caption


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
    assert "I've curated" in caption
    assert "לwedding" not in caption


def test_hebrew_locale_replaces_llm_caption() -> None:
    assert should_replace_outfit_caption("I'd go with this look.", locale="he")
    assert should_replace_outfit_caption("", locale="en")
    assert not should_replace_outfit_caption("I'd go with this look.", locale="en")
    assert should_replace_outfit_caption("בחרתי עבורך לוק לwedding", locale="en")
