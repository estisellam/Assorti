"""Regression tests for outfit modification / slot replacement.

These tests permanently guard against:
- ignored replacement requests (same shoes returned)
- duplicate categories after "another pair of shoes"
- extras leaking a second item for the same slot
"""

from __future__ import annotations

from uuid import UUID

from app.ai.recommendation.active_outfit_state import (
    ActiveOutfitState,
    build_active_outfit_from_items,
    enforce_one_item_per_slot,
)
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.recommendation.outfit_follow_up import FollowUpKind, classify_outfit_follow_up
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext
from app.ai.recommendation.outfit_delta import validate_slot_mutation
from app.ai.recommendation.outfit_refinement import (
    OutfitRefinementContext,
    parse_outfit_refinement,
    refinement_score_adjustment,
)
from app.ai.recommendation.outfit_slot_engine import complete_outfit_slot
from app.ai.recommendation.thermal_semantics import outfit_thermal_burden
from app.ai.recommendation.outfit_validator import validate_outfit_structure
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext

DRESS_ID = UUID("11111111-1111-4111-8111-111111111111")
SHOES_A_ID = UUID("22222222-2222-4222-8222-222222222222")
SHOES_B_ID = UUID("33333333-3333-4333-8333-333333333333")
SHOES_C_ID = UUID("44444444-4444-4444-8444-444444444444")
JACKET_A_ID = UUID("55555555-5555-4555-8555-555555555555")
JACKET_B_ID = UUID("66666666-6666-4666-8666-666666666666")
BAG_A_ID = UUID("77777777-7777-4777-8777-777777777777")
BAG_B_ID = UUID("88888888-8888-4888-8888-888888888888")
DRESS_B_ID = UUID("99999999-9999-4999-8999-999999999999")


def _item(
    item_id: UUID,
    category: str,
    name: str,
    *,
    color: str = "black",
    metadata: GarmentFashionMetadata | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        tags=[],
        fashion_metadata=metadata,
    )


def _full_wardrobe() -> list[WardrobeItemContext]:
    return [
        _item(DRESS_ID, "Dresses", "Silk Dress", color="red"),
        _item(DRESS_B_ID, "Dresses", "Linen Dress", color="beige"),
        _item(SHOES_A_ID, "Heels", "Black Heels", color="black"),
        _item(SHOES_B_ID, "Loafers", "Beige Loafers", color="beige"),
        _item(SHOES_C_ID, "Sneakers", "White Sneakers", color="white"),
        _item(JACKET_A_ID, "Blazers", "Navy Blazer", color="navy"),
        _item(JACKET_B_ID, "Jackets", "Cream Jacket", color="cream"),
        _item(BAG_A_ID, "Handbags", "Black Bag", color="black"),
        _item(BAG_B_ID, "Handbags", "Tan Tote", color="tan"),
    ]


def _history_for(item_ids: list[UUID]) -> list[ConversationHistoryEntry]:
    return [
        ConversationHistoryEntry(
            role="assistant",
            content="Here is your look.",
            outfit_generated=True,
            generated_outfit_item_ids=item_ids,
        ),
    ]


def _active_outfit(
    item_ids: tuple[UUID, ...],
    items: list[WardrobeItemContext],
) -> ActiveOutfitState:
    return build_active_outfit_from_items(
        item_ids,
        items_by_id={item.id: item for item in items},
        style="classic",
        occasion="casual",
    )


def _assert_valid_outfit(
    item_ids: tuple[UUID, ...],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> None:
    assert len(item_ids) == len(set(item_ids)), "duplicate item IDs"
    pieces = [items_by_id[item_id] for item_id in item_ids if item_id in items_by_id]
    buckets = [engine_bucket(item.category, item.name) for item in pieces]
    assert len(buckets) == len(set(buckets)), f"duplicate categories: {buckets}"
    valid, reasons = validate_outfit_structure(tuple(pieces), require_footwear=False)
    assert valid, reasons


def _replace_slot(
    *,
    active: ActiveOutfitState,
    items: list[WardrobeItemContext],
    slot: str,
    message: str,
) -> tuple[ActiveOutfitState, object]:
    follow_up = classify_outfit_follow_up(
        message,
        active_outfit=active,
        history=_history_for(list(active.item_ids)),
        wardrobe_items=items,
    )
    assert follow_up.kind == FollowUpKind.REPLACE_SLOT
    assert follow_up.completion_request is not None
    assert follow_up.completion_request.slot == slot
    assert follow_up.completion_request.replace_existing is True

    previous = active.selected_items.get(slot)
    result = complete_outfit_slot(
        slot=slot,
        active_outfit=active,
        wardrobe_items=items,
        scoring_context=OutfitScoringContext(style="classic", occasion="casual"),
        previous_slot_item_id=previous,
    )
    assert result is not None
    items_by_id = {item.id: item for item in items}
    if result.wardrobe_gap:
        updated = active.without_slot_duplicates(items_by_id=items_by_id)
    else:
        updated = active.with_slot(slot, result.item_id).without_slot_duplicates(
            items_by_id=items_by_id
        )
        if previous is not None:
            updated = updated.with_rejected(previous)
    canonical = enforce_one_item_per_slot(updated.item_ids, items_by_id=items_by_id)
    return build_active_outfit_from_items(
        canonical,
        items_by_id=items_by_id,
        style=active.style,
        occasion=active.occasion,
    ), result


class TestReplaceShoes:
    def test_change_the_shoes_replaces_only_shoes(self) -> None:
        items = _full_wardrobe()
        items_by_id = {item.id: item for item in items}
        active = _active_outfit(
            (DRESS_ID, SHOES_A_ID, JACKET_A_ID, BAG_A_ID),
            items,
        )
        shoes_before = active.selected_items["shoes"]
        other_before = {
            slot: item_id
            for slot, item_id in active.selected_items.items()
            if slot != "shoes"
        }

        updated, result = _replace_slot(
            active=active,
            items=items,
            slot="shoes",
            message="Change the shoes.",
        )

        assert not result.wardrobe_gap
        assert updated.selected_items["shoes"] != shoes_before
        assert updated.selected_items["shoes"] in {SHOES_B_ID, SHOES_C_ID}
        for slot, item_id in other_before.items():
            assert updated.selected_items[slot] == item_id
        shoe_ids = [
            item_id
            for item_id in updated.item_ids
            if item_id in items_by_id
            and engine_bucket(items_by_id[item_id].category, items_by_id[item_id].name)
            == "shoe"
        ]
        assert len(shoe_ids) == 1
        _assert_valid_outfit(updated.item_ids, items_by_id=items_by_id)


class TestOutfitDeltaValidation:
    def test_replace_fails_when_requested_slot_is_unchanged(self) -> None:
        items = _full_wardrobe()
        active = _active_outfit((DRESS_ID, SHOES_A_ID, JACKET_A_ID), items)

        delta = validate_slot_mutation(
            before=active,
            after=active,
            requested_slots=("shoes",),
            replace_existing=True,
        )

        assert delta.validation_passed is False
        assert delta.failure_reason == "slot_unchanged:shoes"

    def test_replace_passes_when_requested_slot_id_changes(self) -> None:
        items = _full_wardrobe()
        active = _active_outfit((DRESS_ID, SHOES_A_ID, JACKET_A_ID), items)
        updated = active.with_slot("shoes", SHOES_B_ID)

        delta = validate_slot_mutation(
            before=active,
            after=updated,
            requested_slots=("shoes",),
            replace_existing=True,
        )

        assert delta.validation_passed is True
        assert delta.operation == "replace"
        assert delta.added_item_ids == (SHOES_B_ID,)
        assert delta.removed_item_ids == (SHOES_A_ID,)

    def test_add_passes_when_requested_slot_was_missing(self) -> None:
        items = _full_wardrobe()
        active = _active_outfit((DRESS_ID, JACKET_A_ID), items)
        updated = active.with_slot("shoes", SHOES_A_ID)

        delta = validate_slot_mutation(
            before=active,
            after=updated,
            requested_slots=("shoes",),
            replace_existing=False,
        )

        assert delta.validation_passed is True
        assert delta.operation == "add"
        assert delta.added_item_ids == (SHOES_A_ID,)

    def test_remove_passes_when_requested_slot_id_is_removed(self) -> None:
        items = _full_wardrobe()
        items_by_id = {item.id: item for item in items}
        active = _active_outfit((DRESS_ID, SHOES_A_ID, JACKET_A_ID), items)
        updated = active.without_slot("outerwear", items_by_id=items_by_id)

        delta = validate_slot_mutation(
            before=active,
            after=updated,
            requested_slots=("outerwear",),
            replace_existing=False,
            remove_existing=True,
        )

        assert delta.validation_passed is True
        assert delta.operation == "remove"
        assert delta.removed_item_ids == (JACKET_A_ID,)

    def test_remove_fails_when_requested_slot_still_exists(self) -> None:
        items = _full_wardrobe()
        active = _active_outfit((DRESS_ID, SHOES_A_ID, JACKET_A_ID), items)

        delta = validate_slot_mutation(
            before=active,
            after=active,
            requested_slots=("outerwear",),
            replace_existing=False,
            remove_existing=True,
        )

        assert delta.validation_passed is False
        assert delta.failure_reason == "slot_not_removed:outerwear"

    def test_without_jacket_is_remove_not_replace(self) -> None:
        items = _full_wardrobe()
        active = _active_outfit((DRESS_ID, SHOES_A_ID, JACKET_A_ID), items)

        follow_up = classify_outfit_follow_up(
            "בלי הזקט",
            active_outfit=active,
            history=_history_for(list(active.item_ids)),
            wardrobe_items=items,
        )

        assert follow_up.kind == FollowUpKind.REPLACE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "outerwear"
        assert follow_up.completion_request.remove_existing is True
        assert follow_up.completion_request.replace_existing is False


class TestReplaceJacket:
    def test_change_the_jacket_replaces_only_jacket(self) -> None:
        items = _full_wardrobe()
        active = _active_outfit(
            (DRESS_ID, SHOES_A_ID, JACKET_A_ID, BAG_A_ID),
            items,
        )
        other_before = {
            slot: item_id
            for slot, item_id in active.selected_items.items()
            if slot != "outerwear"
        }

        updated, result = _replace_slot(
            active=active,
            items=items,
            slot="outerwear",
            message="Change the jacket.",
        )

        assert not result.wardrobe_gap
        assert updated.selected_items["outerwear"] == JACKET_B_ID
        for slot, item_id in other_before.items():
            assert updated.selected_items[slot] == item_id
        outer_count = sum(
            1
            for item_id in updated.item_ids
            if item_id in {JACKET_A_ID, JACKET_B_ID}
        )
        assert outer_count == 1
        _assert_valid_outfit(updated.item_ids, items_by_id={item.id: item for item in items})


class TestReplaceDress:
    def test_change_the_dress_replaces_only_dress(self) -> None:
        items = _full_wardrobe()
        active = _active_outfit(
            (DRESS_ID, SHOES_A_ID, JACKET_A_ID, BAG_A_ID),
            items,
        )
        other_before = {
            slot: item_id
            for slot, item_id in active.selected_items.items()
            if slot != "dress"
        }

        updated, result = _replace_slot(
            active=active,
            items=items,
            slot="dress",
            message="Change the dress.",
        )

        assert not result.wardrobe_gap
        assert updated.selected_items["dress"] == DRESS_B_ID
        for slot, item_id in other_before.items():
            assert updated.selected_items[slot] == item_id
        dress_count = sum(
            1 for item_id in updated.item_ids if item_id in {DRESS_ID, DRESS_B_ID}
        )
        assert dress_count == 1
        _assert_valid_outfit(updated.item_ids, items_by_id={item.id: item for item in items})


class TestReplaceWhenNoAlternativeExists:
    def test_change_shoes_with_only_one_pair_explains_gap(self) -> None:
        items = [
            _item(DRESS_ID, "Dresses", "Silk Dress", color="red"),
            _item(SHOES_A_ID, "Heels", "Black Heels", color="black"),
            _item(JACKET_A_ID, "Blazers", "Navy Blazer", color="navy"),
            _item(BAG_A_ID, "Handbags", "Black Bag", color="black"),
        ]
        active = _active_outfit(
            (DRESS_ID, SHOES_A_ID, JACKET_A_ID, BAG_A_ID),
            items,
        )

        updated, result = _replace_slot(
            active=active,
            items=items,
            slot="shoes",
            message="Change the shoes.",
        )

        assert result.wardrobe_gap is True
        assert result.item_id == SHOES_A_ID
        shoe_ids = [
            item_id
            for item_id in updated.item_ids
            if item_id == SHOES_A_ID
        ]
        assert len(shoe_ids) == 1
        assert updated.selected_items.get("shoes") == SHOES_A_ID
        _assert_valid_outfit(updated.item_ids, items_by_id={item.id: item for item in items})


class TestMultipleConsecutiveReplacements:
    def test_replace_shoes_three_times_never_duplicates(self) -> None:
        items = _full_wardrobe()
        items_by_id = {item.id: item for item in items}
        active = _active_outfit(
            (DRESS_ID, SHOES_A_ID, JACKET_A_ID, BAG_A_ID),
            items,
        )

        for message in ("Change the shoes.", "Change the shoes.", "Give me another pair of shoes."):
            active, result = _replace_slot(
                active=active,
                items=items,
                slot="shoes",
                message=message,
            )
            assert result is not None
            shoe_ids = [
                item_id
                for item_id in active.item_ids
                if item_id in items_by_id
                and engine_bucket(items_by_id[item_id].category, items_by_id[item_id].name)
                == "shoe"
            ]
            assert len(shoe_ids) == 1
            assert len(active.item_ids) == len(set(active.item_ids))
            _assert_valid_outfit(active.item_ids, items_by_id=items_by_id)


class TestReplaceDifferentCategoriesSequentially:
    def test_shoes_then_jacket_then_bag(self) -> None:
        items = _full_wardrobe()
        items_by_id = {item.id: item for item in items}
        active = _active_outfit(
            (DRESS_ID, SHOES_A_ID, JACKET_A_ID, BAG_A_ID),
            items,
        )

        shoes_before = active.selected_items["shoes"]
        active, _ = _replace_slot(
            active=active,
            items=items,
            slot="shoes",
            message="Change the shoes.",
        )
        assert active.selected_items["shoes"] != shoes_before
        shoes_after = active.selected_items["shoes"]

        jacket_before = active.selected_items["outerwear"]
        active, _ = _replace_slot(
            active=active,
            items=items,
            slot="outerwear",
            message="Change the jacket.",
        )
        assert active.selected_items["outerwear"] != jacket_before
        assert active.selected_items["shoes"] == shoes_after

        bag_before = active.selected_items["bag"]
        active, _ = _replace_slot(
            active=active,
            items=items,
            slot="bag",
            message="Change the bag.",
        )
        assert active.selected_items["bag"] != bag_before
        assert active.selected_items["shoes"] == shoes_after
        assert active.selected_items["outerwear"] != jacket_before
        _assert_valid_outfit(active.item_ids, items_by_id=items_by_id)


class TestExtrasCannotCreateDuplicateShoes:
    def test_another_pair_of_shoes_clears_extra_shoes(self) -> None:
        """Regression: shoes stuck in extra_item_ids must not survive replacement."""
        items = _full_wardrobe()
        items_by_id = {item.id: item for item in items}
        active = ActiveOutfitState(
            selected_items={
                "dress": DRESS_ID,
                "outerwear": JACKET_A_ID,
                "bag": BAG_A_ID,
            },
            extra_item_ids=(SHOES_A_ID,),
            style="classic",
            occasion="casual",
        )

        follow_up = classify_outfit_follow_up(
            "Give me another pair of shoes.",
            active_outfit=active,
            history=_history_for([DRESS_ID, SHOES_A_ID, JACKET_A_ID, BAG_A_ID]),
            wardrobe_items=items,
        )
        assert follow_up.kind == FollowUpKind.REPLACE_SLOT
        assert follow_up.completion_request is not None

        result = complete_outfit_slot(
            slot="shoes",
            active_outfit=active,
            wardrobe_items=items,
            scoring_context=OutfitScoringContext(style="classic", occasion="casual"),
            previous_slot_item_id=SHOES_A_ID,
        )
        assert result is not None
        assert not result.wardrobe_gap
        assert result.item_id != SHOES_A_ID

        updated = active.with_slot("shoes", result.item_id).without_slot_duplicates(
            items_by_id=items_by_id
        )
        canonical = enforce_one_item_per_slot(updated.item_ids, items_by_id=items_by_id)
        shoe_ids = [
            item_id
            for item_id in canonical
            if engine_bucket(items_by_id[item_id].category, items_by_id[item_id].name) == "shoe"
        ]
        assert len(shoe_ids) == 1
        assert SHOES_A_ID not in canonical


class TestRefinementScoreRejectsUnchangedSlot:
    def test_exact_same_outfit_is_penalized_for_slot_swap(self) -> None:
        refinement = OutfitRefinementContext(
            base_item_ids=(DRESS_ID, SHOES_A_ID, JACKET_A_ID),
            refinement_kind="swap",
            target_slots=("shoes",),
            locked_item_ids=(DRESS_ID, JACKET_A_ID),
            excluded_item_ids=(SHOES_A_ID,),
            require_different_outfit=False,
        )
        assert refinement_score_adjustment(
            (DRESS_ID, SHOES_A_ID, JACKET_A_ID),
            refinement=refinement,
        ) < 0
        assert refinement_score_adjustment(
            (DRESS_ID, SHOES_B_ID, JACKET_A_ID),
            refinement=refinement,
        ) > 0

    def test_parse_change_the_shoes_excludes_current_shoes(self) -> None:
        items = _full_wardrobe()
        history = _history_for([DRESS_ID, SHOES_A_ID, JACKET_A_ID, BAG_A_ID])
        refinement = parse_outfit_refinement(
            "Change the shoes.",
            history=history,
            wardrobe_items=items,
        )
        assert refinement is not None
        assert refinement.target_slots == ("shoes",)
        assert SHOES_A_ID in refinement.excluded_item_ids
        assert SHOES_A_ID not in refinement.locked_item_ids
        assert DRESS_ID in refinement.locked_item_ids


class TestThermalRefinement:
    def test_hot_active_outfit_removes_warm_layer_without_replacement(self) -> None:
        dress = _item(
            DRESS_ID,
            "Dress",
            "White Dress",
            color="white",
            metadata=GarmentFashionMetadata(engine_bucket="dress"),
        )
        shoes = _item(
            SHOES_A_ID,
            "Heels",
            "Red Heels",
            color="red",
            metadata=GarmentFashionMetadata(engine_bucket="shoe", shoe_type="heel"),
        )
        sweater = _item(
            JACKET_A_ID,
            "Knitwear",
            "Olive Knit Sweater",
            color="olive",
            metadata=GarmentFashionMetadata(
                engine_bucket="outer",
                subcategory="sweater",
                material="wool",
                texture="knit",
                layer_role="warm_layer",
                suitable_seasons=["autumn", "winter"],
            ),
        )
        items = [dress, shoes, sweater]
        active = _active_outfit((dress.id, sweater.id, shoes.id), items)
        items_by_id = {item.id: item for item in items}

        follow_up = classify_outfit_follow_up(
            "חם לי",
            active_outfit=active,
            history=_history_for(list(active.item_ids)),
            wardrobe_items=items,
        )

        assert follow_up.kind == FollowUpKind.REPLACE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.remove_existing is True
        assert follow_up.completion_request.slot == "outerwear"
        updated = active.without_slot("outerwear", items_by_id=items_by_id)
        delta = validate_slot_mutation(
            before=active,
            after=updated,
            requested_slots=("outerwear",),
            replace_existing=False,
            remove_existing=True,
        )
        assert delta.validation_passed is True
        assert sweater.id not in updated.item_ids
        assert outfit_thermal_burden(updated.item_ids, items_by_id=items_by_id) < outfit_thermal_burden(
            active.item_ids,
            items_by_id=items_by_id,
        )
