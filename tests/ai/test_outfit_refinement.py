"""Outfit refinement detection tests."""

from __future__ import annotations

from uuid import uuid4

import pytest

from app.ai.recommendation.outfit_refinement import (
    collect_previous_outfit_signatures,
    is_outfit_refinement_request,
    parse_outfit_refinement,
    refinement_score_adjustment,
)
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext


@pytest.mark.parametrize(
    "message",
    [
        "Make it more bold",
        "More colorful please",
        "Make it more elegant",
        "Show me another option.",
        "Give me something bolder.",
        "Try a more casual look.",
        "I don't like this one.",
        "Can you make it more elegant?",
        "Different shoes.",
        "Different jacket.",
        "Another outfit.",
        "Generate one more.",
        "יותר נועז",
        "תחליפי רק את הנעליים",
        "החליפי חולצה",
        "תחליפי חולצה",
        "יותר אלגנטי",
        "בלי עקבים",
        "תני לי עוד אחד",
        "עוד לוק",
    ],
)
def test_detects_common_refinement_phrases(message: str) -> None:
    assert is_outfit_refinement_request(message)


@pytest.mark.parametrize(
    "message",
    [
        "Analyze my wardrobe",
        "Good morning",
        "Does navy work with beige?",
    ],
)
def test_non_refinement_phrases_are_rejected(message: str) -> None:
    assert not is_outfit_refinement_request(message)


def test_parse_refinement_requires_prior_generated_outfit() -> None:
    first = uuid4()
    second = uuid4()
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="Here is your look.",
            outfit_generated=True,
            generated_outfit_item_ids=[first, second],
        ),
    ]
    refinement = parse_outfit_refinement("Show me another option.", history=history)
    assert refinement is not None
    assert refinement.refinement_kind == "different"
    assert refinement.base_item_ids == (first, second)
    assert refinement.rejected_signatures == ((first, second),)


def test_refinement_penalizes_exact_repeat() -> None:
    from app.ai.recommendation.outfit_refinement import OutfitRefinementContext

    first = uuid4()
    second = uuid4()
    third = uuid4()
    base = (first, second, third)
    refinement = OutfitRefinementContext(
        base_item_ids=base,
        refinement_kind="bold",
        increase_boldness=True,
    )
    assert refinement_score_adjustment(base, refinement=refinement) < 0
    assert refinement_score_adjustment((uuid4(), uuid4(), uuid4()), refinement=refinement) > 0


def test_refinement_penalizes_any_previous_outfit_signature() -> None:
    from app.ai.recommendation.outfit_refinement import OutfitRefinementContext

    outfit_a = (uuid4(), uuid4())
    outfit_b = (uuid4(), uuid4())
    refinement = OutfitRefinementContext(
        base_item_ids=outfit_b,
        refinement_kind="colorful",
        increase_color=True,
        rejected_signatures=(outfit_a, outfit_b),
    )
    assert refinement_score_adjustment(outfit_a, refinement=refinement) < -10
    assert refinement_score_adjustment(outfit_b, refinement=refinement) < -10


def test_collect_previous_outfit_signatures_deduplicates() -> None:
    first = uuid4()
    second = uuid4()
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="Look",
            outfit_generated=True,
            generated_outfit_item_ids=[first, second],
        ),
        ConversationHistoryEntry(
            role="assistant",
            content="Same look again",
            outfit_generated=True,
            generated_outfit_item_ids=[second, first],
        ),
    ]
    signatures = collect_previous_outfit_signatures(history)
    assert len(signatures) == 1


def test_parse_refinement_detects_prefer_different_shoes() -> None:
    dress = uuid4()
    shoes = uuid4()
    blazer = uuid4()
    bag = uuid4()
    items = [
        WardrobeItemContext(id=dress, name="Dress", category="Dresses", color="multi", tags=[]),
        WardrobeItemContext(id=shoes, name="Zebra Heels", category="Heels", color="black", tags=[]),
        WardrobeItemContext(id=blazer, name="Blazer", category="Blazers", color="beige", tags=[]),
        WardrobeItemContext(id=bag, name="Bag", category="Bags", color="black", tags=[]),
    ]
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="Summer Riviera",
            outfit_generated=True,
            generated_outfit_item_ids=[dress, shoes, blazer, bag],
        ),
    ]
    refinement = parse_outfit_refinement(
        "I like the outfit, but I'd like different shoes.",
        history=history,
        wardrobe_items=items,
    )
    assert refinement is not None
    assert refinement.target_slots == ("shoes",)
    assert refinement.require_different_outfit is False
    assert set(refinement.locked_item_ids) == {dress, blazer, bag}


def test_slot_refinement_does_not_require_full_outfit_regeneration() -> None:
    from app.ai.recommendation.outfit_refinement import OutfitRefinementContext

    dress = uuid4()
    shoes = uuid4()
    blazer = uuid4()
    refinement = OutfitRefinementContext(
        base_item_ids=(dress, shoes, blazer),
        refinement_kind="swap",
        target_slots=("shoes",),
        locked_item_ids=(dress, blazer),
        excluded_item_ids=(shoes,),
        require_different_outfit=False,
    )
    replacement_shoes = uuid4()
    assert refinement_score_adjustment(
        (dress, replacement_shoes, blazer),
        refinement=refinement,
    ) > 0
    assert refinement_score_adjustment(
        (dress, shoes, blazer),
        refinement=refinement,
    ) < 0
    assert refinement_score_adjustment(
        (dress, shoes),
        refinement=refinement,
    ) < 0


def test_parse_refinement_extracts_multiple_target_slots() -> None:
    dress = uuid4()
    shoes = uuid4()
    bag = uuid4()
    items = [
        WardrobeItemContext(id=dress, name="Dress", category="Dresses", color="red", tags=[]),
        WardrobeItemContext(id=shoes, name="Heels", category="Heels", color="black", tags=[]),
        WardrobeItemContext(id=bag, name="Bag", category="Bags", color="black", tags=[]),
    ]
    history = [
        ConversationHistoryEntry(
            role="assistant",
            content="Look",
            outfit_generated=True,
            generated_outfit_item_ids=[dress, shoes, bag],
        ),
    ]
    refinement = parse_outfit_refinement(
        "Swap the shoes and the bag.",
        history=history,
        wardrobe_items=items,
    )
    assert refinement is not None
    assert set(refinement.target_slots) == {"shoes", "bag"}
    assert dress in refinement.locked_item_ids
    assert shoes in refinement.excluded_item_ids
    assert bag in refinement.excluded_item_ids
