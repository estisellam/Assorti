"""Tests for conversation title inference and display."""

from __future__ import annotations

from modules.stylist.conversation_titles import (
    display_conversation_title,
    infer_conversation_title,
    is_default_conversation_title,
)


def test_is_default_conversation_title() -> None:
    assert is_default_conversation_title("New conversation")
    assert is_default_conversation_title(" new styling session ")
    assert not is_default_conversation_title("Wedding Guest Outfit")


def test_infer_conversation_title_from_quick_actions() -> None:
    assert (
        infer_conversation_title(
            content="Analyze my wardrobe and highlight gaps or imbalances.",
            explicit_intent="wardrobe_analysis",
        )
        == "Wardrobe Analysis"
    )
    assert (
        infer_conversation_title(
            content="What should I buy next to improve my wardrobe balance?",
            explicit_intent="shopping_recommendation",
        )
        == "Shopping Advice"
    )
    assert (
        infer_conversation_title(
            content="Help me evaluate how a new clothing item would fit my wardrobe.",
            explicit_intent="item_evaluation",
        )
        == "Match This Item"
    )
    assert (
        infer_conversation_title(
            content="Suggest a refined outfit for work using my wardrobe.",
            explicit_intent="outfit_recommendation",
            requested_occasion="work",
        )
        == "Office Capsule Wardrobe"
    )


def test_infer_conversation_title_from_occasion_keywords() -> None:
    assert (
        infer_conversation_title(
            content="I need something elegant for a summer wedding.",
            requested_occasion="wedding",
        )
        == "Wedding Guest Outfit"
    )
    assert (
        infer_conversation_title(
            content="Planning outfits for my trip to Italy.",
            requested_season="summer",
        )
        == "Summer Vacation Looks"
    )


def test_display_conversation_title_never_shows_placeholder() -> None:
    assert display_conversation_title("New conversation") == "Personal Styling Session"
    assert display_conversation_title("Summer Wedding Outfit") == "Summer Wedding Outfit"
