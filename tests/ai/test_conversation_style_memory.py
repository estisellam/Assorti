"""Conversation style memory tests."""

from __future__ import annotations

from uuid import uuid4

from app.ai.persona.conversation_style_memory import analyze_conversation_style_memory
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext


def test_surfaces_color_refinement_pattern_with_evidence() -> None:
    history = [
        ConversationHistoryEntry(role="assistant", content="Here is a look.", outfit_generated=True),
        ConversationHistoryEntry(role="user", content="Make it more colorful"),
        ConversationHistoryEntry(role="assistant", content="Brighter version.", outfit_generated=True),
        ConversationHistoryEntry(role="user", content="More colorful please"),
    ]
    insights = analyze_conversation_style_memory(history)
    assert any("color contrast" in observation.lower() for observation in insights.editorial_observations)


def test_does_not_invent_preferences_without_evidence() -> None:
    history = [
        ConversationHistoryEntry(role="user", content="Build me an outfit for dinner"),
        ConversationHistoryEntry(role="assistant", content="Try this.", outfit_generated=True),
    ]
    insights = analyze_conversation_style_memory(history)
    assert insights.editorial_observations == ()


def test_structured_silhouette_observation_requires_repeated_outfits() -> None:
    blazer = uuid4()
    trousers = uuid4()
    items_by_id = {
        blazer: WardrobeItemContext(
            id=blazer,
            name="Structured Blazer",
            category="Outerwear",
            color="Navy",
            image_path=None,
        ),
        trousers: WardrobeItemContext(
            id=trousers,
            name="Tailored Trousers",
            category="Bottoms",
            color="Black",
            image_path=None,
        ),
    }
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="Look one",
            outfit_generated=True,
            generated_outfit_item_ids=[blazer, trousers],
        ),
        ConversationHistoryEntry(
            role="assistant",
            content="Look two",
            outfit_generated=True,
            generated_outfit_item_ids=[blazer, trousers],
        ),
    ]
    insights = analyze_conversation_style_memory(history, items_by_id=items_by_id)
    assert any("structured" in observation.lower() for observation in insights.editorial_observations)
