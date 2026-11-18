"""Tests for shared outfit-generation intent patterns."""

import pytest

from app.ai.recommendation.outfit_intent_patterns import (
    is_outfit_generation_request,
    is_vague_outfit_generation_request,
)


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
        "Dress me for dinner.",
        "Suggest an outfit for the office.",
        "Recommend clothes for work.",
        "Put together something elegant.",
        "Help me create a party outfit.",
        "Build me an outfit color pink",
        "Build me a pink outfit.",
        "Create a black office outfit.",
        "Give me a beige summer look.",
        "I want something colorful.",
        "Style me using white.",
        "Build an elegant navy outfit.",
        "Match these clothes",
        "בנה לי לוק להיום",
        "התאם לי לאירוע",
        "לוק לסוף השבוע",
        "יש לי חתונה",
        "תלבישי אותי לחתונה",
        "תבני לי לוק למסיבת בנות",
        "היי אדל תבני לי לוק נועד למסיבת בנות",
        "לוק לעבודה",
        "משהו אלגנטי אבל נוח",
        "Something elegant but comfortable",
        "Build me an outfit for school.",
        "School outfit please.",
        "What should I wear to school?",
        "תבני לי לוק לבית ספר",
    ],
)
def test_outfit_generation_phrases_are_detected(message: str) -> None:
    assert is_outfit_generation_request(message) is True


@pytest.mark.parametrize(
    "message",
    [
        "Tell me something interesting about fashion.",
        "What is color theory?",
        "How do I care for silk?",
        "What are the latest trends?",
        "Does navy work with beige?",
        "What colors work with red?",
        "How can I make jeans look more elegant?",
        "איזה צבע מתאים לאדום?",
        "What should I buy next?",
    ],
)
def test_non_outfit_phrases_are_not_detected(message: str) -> None:
    assert is_outfit_generation_request(message) is False


def test_vague_outfit_request_without_occasion() -> None:
    assert is_vague_outfit_generation_request("Build a colorful look.") is True


def test_specific_outfit_request_is_not_vague() -> None:
    assert is_vague_outfit_generation_request("Build a colorful outfit for tonight.") is False
