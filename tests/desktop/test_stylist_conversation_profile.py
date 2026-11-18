"""Conversation profile and intent chip tests."""

from __future__ import annotations


def test_color_question_does_not_default_to_occasion_chips() -> None:
    from modules.stylist.conversation_profile import infer_pending_clarification_field

    assert infer_pending_clarification_field("What colors do you already have?") is None


def test_color_intent_has_color_specific_suggestions() -> None:
    from modules.stylist.conversation_profile import suggestions_for_intent

    labels = [label for label, _message in suggestions_for_intent("style_question")]
    assert "Missing colors" in labels
    assert "Wedding" not in labels


def test_outfit_intent_has_refinement_suggestions() -> None:
    from modules.stylist.conversation_profile import suggestions_for_intent

    labels = [label for label, _message in suggestions_for_intent("outfit_recommendation")]
    assert "More bold" in labels
    assert "More colorful" in labels
