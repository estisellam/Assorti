"""Regression tests for active outfit follow-up routing."""

from uuid import UUID

from app.ai.recommendation.active_outfit_state import (
    ActiveOutfitState,
    build_active_outfit_from_items,
)
from app.ai.recommendation.outfit_completion import (
    is_outfit_completion_message,
    parse_outfit_completion,
)
from app.ai.recommendation.outfit_follow_up import (
    FollowUpKind,
    classify_outfit_follow_up,
    is_explicit_new_outfit_request,
)
from app.ai.recommendation.outfit_refinement import parse_outfit_refinement
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import UserOutfitConstraints
from app.ai.recommendation.outfit_slot_engine import complete_outfit_slot
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary


def _item(
    item_id: UUID,
    category: str,
    name: str,
    *,
    color: str,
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


RED_DRESS_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
BEIGE_LOAFERS_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
BLACK_HEELS_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


def _history_with_red_dress() -> list[ConversationHistoryEntry]:
    return [
        ConversationHistoryEntry(
            role="assistant",
            content="Here is your red look.",
            outfit_generated=True,
            generated_outfit_item_ids=[RED_DRESS_ID],
        ),
    ]


BLAZER_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
BAG_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
PINK_HEELS_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")


def _history_with_full_outfit() -> list[ConversationHistoryEntry]:
    return [
        ConversationHistoryEntry(
            role="assistant",
            content="Summer Riviera",
            outfit_generated=True,
            generated_outfit_item_ids=[RED_DRESS_ID, BEIGE_LOAFERS_ID, BLAZER_ID, BAG_ID],
        ),
    ]


def _wardrobe(*items: WardrobeItemContext, history: list[ConversationHistoryEntry] | None = None) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
        conversation_history=history or [],
    )


def _full_outfit_items() -> list[WardrobeItemContext]:
    return [
        _item(RED_DRESS_ID, "Dresses", "Striped Dress", color="multi"),
        _item(BEIGE_LOAFERS_ID, "Loafers", "Beige Loafers", color="beige"),
        _item(BLACK_HEELS_ID, "Heels", "Zebra Heels", color="black"),
        _item(BLAZER_ID, "Blazers", "Tailored Blazer", color="beige"),
        _item(BAG_ID, "Handbags", "Drawstring Bag", color="black"),
    ]


class TestDifferentShoesRefinement:
    def test_prefer_different_shoes_is_replace_slot(self) -> None:
        items = _full_outfit_items()
        items_by_id = {item.id: item for item in items}
        active = build_active_outfit_from_items(
            (RED_DRESS_ID, BLACK_HEELS_ID, BLAZER_ID, BAG_ID),
            items_by_id=items_by_id,
        )
        follow_up = classify_outfit_follow_up(
            "I like the outfit, but I'd like different shoes.",
            active_outfit=active,
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )
        assert follow_up.kind == FollowUpKind.REPLACE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "shoes"
        assert follow_up.completion_request.replace_existing is True

    def test_different_shoes_preserves_non_shoe_garments(self) -> None:
        items = _full_outfit_items()
        items_by_id = {item.id: item for item in items}
        active = build_active_outfit_from_items(
            (RED_DRESS_ID, BLACK_HEELS_ID, BLAZER_ID, BAG_ID),
            items_by_id=items_by_id,
        )
        result = complete_outfit_slot(
            slot="shoes",
            active_outfit=active,
            wardrobe_items=items,
            scoring_context=OutfitScoringContext(style="classic", occasion="casual"),
            previous_slot_item_id=BLACK_HEELS_ID,
        )
        assert result is not None
        assert not result.wardrobe_gap
        updated = active.with_slot("shoes", result.item_id)
        assert updated.selected_items["dress"] == RED_DRESS_ID
        assert updated.selected_items["outerwear"] == BLAZER_ID
        assert BAG_ID in updated.item_ids
        assert result.item_id != BLACK_HEELS_ID

    def test_no_alternative_shoes_reports_gap_without_dropping_blazer(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Striped Dress", color="multi")
        heels = _item(BLACK_HEELS_ID, "Heels", "Zebra Heels", color="black")
        blazer = _item(BLAZER_ID, "Blazers", "Tailored Blazer", color="beige")
        bag = _item(BAG_ID, "Handbags", "Drawstring Bag", color="black")
        active = build_active_outfit_from_items(
            (RED_DRESS_ID, BLACK_HEELS_ID, BLAZER_ID, BAG_ID),
            items_by_id={
                dress.id: dress,
                heels.id: heels,
                blazer.id: blazer,
                bag.id: bag,
            },
        )
        result = complete_outfit_slot(
            slot="shoes",
            active_outfit=active,
            wardrobe_items=[dress, heels, blazer, bag],
            scoring_context=OutfitScoringContext(style="classic", occasion="casual"),
            previous_slot_item_id=BLACK_HEELS_ID,
        )
        assert result is not None
        assert result.wardrobe_gap is True
        assert result.item_id == BLACK_HEELS_ID
        assert BLAZER_ID in active.item_ids


class TestActiveOutfitRestorePreservesUnknownItems:
    def test_restore_keeps_unmapped_history_items_in_extra_item_ids(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Striped Dress", color="multi")
        heels = _item(BLACK_HEELS_ID, "Heels", "Zebra Heels", color="black")
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Summer Riviera",
                outfit_generated=True,
                generated_outfit_item_ids=[RED_DRESS_ID, BLACK_HEELS_ID, BLAZER_ID],
            ),
        ]
        from app.ai.recommendation.active_outfit_state import restore_active_outfit

        restored = restore_active_outfit(
            session_state=None,
            history=history,
            wardrobe_items=[dress, heels],
        )
        assert restored is not None
        assert BLAZER_ID in restored.extra_item_ids
        assert BLAZER_ID in restored.item_ids


class TestMatchMeShoesRouting:
    def test_match_me_shoes_is_completion_message(self) -> None:
        assert is_outfit_completion_message("Match me shoes.")

    def test_match_me_shoes_classifies_as_complete_slot(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Red Midi Dress", color="red")
        active = build_active_outfit_from_items(
            (RED_DRESS_ID,),
            items_by_id={dress.id: dress},
            style="classic",
            occasion="casual",
        )
        follow_up = classify_outfit_follow_up(
            "Match me shoes.",
            active_outfit=active,
            history=_history_with_red_dress(),
            wardrobe_items=[dress],
        )
        assert follow_up.kind == FollowUpKind.COMPLETE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "shoes"

    def test_match_me_shoes_preserves_red_dress(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Red Midi Dress", color="red")
        loafers = _item(BEIGE_LOAFERS_ID, "Loafers", "Beige Loafers", color="beige")
        heels = _item(BLACK_HEELS_ID, "Heels", "Black Heels", color="black")
        active = ActiveOutfitState(
            selected_items={"dress": RED_DRESS_ID},
            locked_slots=frozenset({"dress"}),
            style="classic",
            occasion="casual",
        )
        request = parse_outfit_completion("Match me shoes.", active_outfit=active)
        assert request is not None
        result = complete_outfit_slot(
            slot=request.slot,
            active_outfit=active,
            wardrobe_items=[dress, loafers, heels],
            scoring_context=OutfitScoringContext(style="classic", occasion="casual"),
        )
        assert result is not None
        assert result.item_id in {BEIGE_LOAFERS_ID, BLACK_HEELS_ID}
        updated = active.with_slot("shoes", result.item_id)
        assert updated.selected_items["dress"] == RED_DRESS_ID
        assert "shoes" in updated.selected_items


class TestActiveOutfitContinuity:
    def test_hebrew_replace_shoes_routes_to_existing_slot(self) -> None:
        items = _full_outfit_items()
        items_by_id = {item.id: item for item in items}
        active = build_active_outfit_from_items(
            (RED_DRESS_ID, BEIGE_LOAFERS_ID, BLAZER_ID),
            items_by_id=items_by_id,
        )

        follow_up = classify_outfit_follow_up(
            "תחליפי נעליים",
            active_outfit=active,
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )

        assert follow_up.kind == FollowUpKind.REPLACE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "shoes"
        assert follow_up.completion_request.replace_existing is True

    def test_hebrew_bring_shoes_adds_when_slot_missing(self) -> None:
        items = _full_outfit_items()
        active = build_active_outfit_from_items(
            (RED_DRESS_ID, BLAZER_ID),
            items_by_id={item.id: item for item in items},
        )

        follow_up = classify_outfit_follow_up(
            "תביאי נעליים",
            active_outfit=active,
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )

        assert follow_up.kind == FollowUpKind.COMPLETE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "shoes"
        assert follow_up.completion_request.replace_existing is False

    def test_hebrew_bring_shoes_replaces_when_slot_exists(self) -> None:
        items = _full_outfit_items()
        active = build_active_outfit_from_items(
            (RED_DRESS_ID, BEIGE_LOAFERS_ID, BLAZER_ID),
            items_by_id={item.id: item for item in items},
        )

        follow_up = classify_outfit_follow_up(
            "תביאי נעליים",
            active_outfit=active,
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )

        assert follow_up.kind == FollowUpKind.COMPLETE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "shoes"

    def test_add_bag_is_slot_completion(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Red Dress", color="red")
        active = ActiveOutfitState(selected_items={"dress": RED_DRESS_ID})
        follow_up = classify_outfit_follow_up(
            "I also need a bag.",
            active_outfit=active,
            history=_history_with_red_dress(),
            wardrobe_items=[dress],
        )
        assert follow_up.kind == FollowUpKind.COMPLETE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "bag"

    def test_make_it_more_elegant_is_style_adjustment(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Red Dress", color="red")
        active = ActiveOutfitState(selected_items={"dress": RED_DRESS_ID})
        follow_up = classify_outfit_follow_up(
            "Make it more elegant.",
            active_outfit=active,
            history=_history_with_red_dress(),
            wardrobe_items=[dress],
        )
        assert follow_up.kind == FollowUpKind.STYLE_ADJUST

    def test_show_me_another_option_routes_to_full_refinement(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Red Dress", color="red")
        active = ActiveOutfitState(selected_items={"dress": RED_DRESS_ID})
        follow_up = classify_outfit_follow_up(
            "Show me another option.",
            active_outfit=active,
            history=_history_with_red_dress(),
            wardrobe_items=[dress],
        )
        assert follow_up.kind == FollowUpKind.NONE

    def test_hebrew_hot_summer_context_routes_as_refinement(self) -> None:
        items = _full_outfit_items()
        refinement = parse_outfit_refinement(
            "אבל זה בקיץ ויהיה חם",
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )
        assert refinement is not None
        assert refinement.refinement_kind == "context"
        assert refinement.requested_season == "summer"
        assert refinement.temperature_context == "hot"
        assert refinement.target_slots == ("outerwear",)
        assert BLAZER_ID in refinement.excluded_item_ids
        assert RED_DRESS_ID in refinement.locked_item_ids

    def test_english_cold_evening_context_routes_as_refinement(self) -> None:
        items = _full_outfit_items()
        refinement = parse_outfit_refinement(
            "It will be cold in the evening",
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )
        assert refinement is not None
        assert refinement.requested_season == "winter"
        assert refinement.temperature_context == "cold"
        assert refinement.target_slots == ("outerwear",)
        assert refinement.excluded_item_ids == ()

    def test_outdoor_context_targets_shoes_without_inventing_temperature(self) -> None:
        refinement = parse_outfit_refinement(
            "I'll be outside a lot",
            history=_history_with_full_outfit(),
            wardrobe_items=_full_outfit_items(),
        )
        assert refinement is not None
        assert refinement.environment_context == "outdoor"
        assert refinement.temperature_context is None
        assert refinement.requested_season is None
        assert refinement.target_slots == ("shoes",)
        assert BEIGE_LOAFERS_ID in refinement.excluded_item_ids
        assert BLAZER_ID in refinement.locked_item_ids

    def test_hebrew_outdoor_context_targets_shoes_without_temperature(self) -> None:
        refinement = parse_outfit_refinement(
            "אהיה הרבה בחוץ",
            history=_history_with_full_outfit(),
            wardrobe_items=_full_outfit_items(),
        )
        assert refinement is not None
        assert refinement.environment_context == "outdoor"
        assert refinement.temperature_context is None
        assert refinement.requested_season is None
        assert refinement.target_slots == ("shoes",)

    def test_negated_weather_does_not_create_hot_context(self) -> None:
        refinement = parse_outfit_refinement(
            "It won't be hot",
            history=_history_with_full_outfit(),
            wardrobe_items=_full_outfit_items(),
        )
        assert refinement is None

    def test_hebrew_negated_weather_does_not_create_hot_context(self) -> None:
        refinement = parse_outfit_refinement(
            "לא יהיה חם",
            history=_history_with_full_outfit(),
            wardrobe_items=_full_outfit_items(),
        )
        assert refinement is None

    def test_evening_without_cold_does_not_add_warmth_constraint(self) -> None:
        refinement = parse_outfit_refinement(
            "זה בערב",
            history=_history_with_full_outfit(),
            wardrobe_items=_full_outfit_items(),
        )
        assert refinement is None

    def test_rain_context_targets_outerwear_and_shoes(self) -> None:
        refinement = parse_outfit_refinement(
            "It might rain and I'll walk a lot",
            history=_history_with_full_outfit(),
            wardrobe_items=_full_outfit_items(),
        )
        assert refinement is not None
        assert refinement.environment_context == "rain"
        assert refinement.temperature_context is None
        assert refinement.target_slots == ("outerwear", "shoes")
        assert BLAZER_ID in refinement.excluded_item_ids
        assert BEIGE_LOAFERS_ID in refinement.excluded_item_ids

    def test_refinement_slots_use_confirmed_engine_bucket_metadata(self) -> None:
        dress = _item(
            RED_DRESS_ID,
            "Dresses",
            "Red Dress",
            color="red",
            metadata=GarmentFashionMetadata(engine_bucket="dress"),
        )
        jacket_saved_as_top = _item(
            BLAZER_ID,
            "Tops",
            "Beige Layer",
            color="beige",
            metadata=GarmentFashionMetadata(engine_bucket="outer", subcategory="jacket"),
        )
        shoes = _item(
            BEIGE_LOAFERS_ID,
            "Shoes",
            "Beige Loafers",
            color="beige",
            metadata=GarmentFashionMetadata(engine_bucket="shoe"),
        )
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is the look.",
                outfit_generated=True,
                generated_outfit_item_ids=[dress.id, shoes.id, jacket_saved_as_top.id],
            )
        ]
        refinement = parse_outfit_refinement(
            "אבל זה בקיץ ויהיה חם",
            history=history,
            wardrobe_items=[dress, shoes, jacket_saved_as_top],
        )
        assert refinement is not None
        assert BLAZER_ID in refinement.excluded_item_ids
        assert BLAZER_ID not in refinement.locked_item_ids

    def test_hebrew_without_jacket_removes_outerwear_only(self) -> None:
        refinement = parse_outfit_refinement(
            "בלי הזקט",
            history=_history_with_full_outfit(),
            wardrobe_items=_full_outfit_items(),
        )
        assert refinement is not None
        assert refinement.target_slots == ("outerwear",)
        assert BLAZER_ID in refinement.excluded_item_ids
        assert RED_DRESS_ID in refinement.locked_item_ids
        assert BEIGE_LOAFERS_ID in refinement.locked_item_ids
        assert BAG_ID in refinement.locked_item_ids

    def test_english_without_jacket_removes_outerwear_only(self) -> None:
        refinement = parse_outfit_refinement(
            "without the jacket",
            history=_history_with_full_outfit(),
            wardrobe_items=_full_outfit_items(),
        )
        assert refinement is not None
        assert refinement.target_slots == ("outerwear",)
        assert BLAZER_ID in refinement.excluded_item_ids
        assert RED_DRESS_ID in refinement.locked_item_ids
        assert BEIGE_LOAFERS_ID in refinement.locked_item_ids
        assert BAG_ID in refinement.locked_item_ids

    def test_hot_context_preserves_outfit_and_drops_warm_outer_layer(self) -> None:
        dress = _item(
            RED_DRESS_ID,
            "Dresses",
            "Red Dress",
            color="red",
            metadata=GarmentFashionMetadata(engine_bucket="dress", primary_color="red", suitable_seasons=["summer"]),
        )
        heels = _item(
            PINK_HEELS_ID,
            "Heels",
            "Pale Pink Heels",
            color="pink",
            metadata=GarmentFashionMetadata(engine_bucket="shoe", shoe_type="heel", heel_category="block", primary_color="pink", suitable_seasons=["summer"]),
        )
        jacket = _item(
            BLAZER_ID,
            "Blazers",
            "Beige Jacket",
            color="beige",
            metadata=GarmentFashionMetadata(engine_bucket="outer", subcategory="jacket", primary_color="beige", material="wool", suitable_seasons=["autumn", "winter"]),
        )
        bag = _item(
            BAG_ID,
            "Handbags",
            "Red Bag",
            color="red",
            metadata=GarmentFashionMetadata(engine_bucket="bag", bag_type="shoulder_bag", primary_color="red"),
        )
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is the look.",
                outfit_generated=True,
                generated_outfit_item_ids=[dress.id, heels.id, jacket.id, bag.id],
            )
        ]
        refinement = parse_outfit_refinement(
            "אבל זה בקיץ ויהיה חם",
            history=history,
            wardrobe_items=[dress, heels, jacket, bag],
        )
        assert refinement is not None
        constraints = UserOutfitConstraints(
            locked_item_ids=refinement.locked_item_ids,
            excluded_item_ids=refinement.excluded_item_ids,
            refinement=refinement,
        )
        candidates = RuleBasedOutfitCandidateEngine().generate_candidates(
            wardrobe_context=_wardrobe(dress, heels, jacket, bag, history=history),
            occasion="casual",
            season=refinement.requested_season,
            style=None,
            user_constraints=constraints,
            limit=5,
        )
        assert candidates
        winner = candidates[0]
        assert dress.id in winner.item_ids
        assert heels.id in winner.item_ids
        assert bag.id in winner.item_ids
        assert jacket.id not in winner.item_ids

    def test_explicit_new_outfit_clears_context(self) -> None:
        assert is_explicit_new_outfit_request("Start fresh with a new outfit.")

    def test_ambiguous_build_request_asks_clarification(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Red Dress", color="red")
        active = ActiveOutfitState(selected_items={"dress": RED_DRESS_ID})
        follow_up = classify_outfit_follow_up(
            "Build me a blue outfit.",
            active_outfit=active,
            history=_history_with_red_dress(),
            wardrobe_items=[dress],
        )
        assert follow_up.kind == FollowUpKind.AMBIGUOUS

    def test_change_only_shoes_is_replace_slot(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Red Dress", color="red")
        active = ActiveOutfitState(
            selected_items={"dress": RED_DRESS_ID, "shoes": BEIGE_LOAFERS_ID},
            locked_slots=frozenset({"dress"}),
        )
        follow_up = classify_outfit_follow_up(
            "Change only the shoes.",
            active_outfit=active,
            history=_history_with_red_dress(),
            wardrobe_items=[dress],
        )
        assert follow_up.kind == FollowUpKind.REPLACE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.replace_existing is True

    def test_add_shoes_to_this_look_completes_slot(self) -> None:
        items = _full_outfit_items()
        follow_up = classify_outfit_follow_up(
            "add shoes to this look",
            active_outfit=None,
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )
        assert follow_up.kind in {FollowUpKind.COMPLETE_SLOT, FollowUpKind.REPLACE_SLOT}
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "shoes"

    def test_hebrew_add_shoes_completes_slot(self) -> None:
        items = _full_outfit_items()
        follow_up = classify_outfit_follow_up(
            "הוסיפי נעליים",
            active_outfit=None,
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )
        assert follow_up.kind in {FollowUpKind.COMPLETE_SLOT, FollowUpKind.REPLACE_SLOT}
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "shoes"

    def test_swap_shoes_and_bag_requests_both_slots(self) -> None:
        items = _full_outfit_items()
        items_by_id = {item.id: item for item in items}
        active = build_active_outfit_from_items(
            (RED_DRESS_ID, BLACK_HEELS_ID, BLAZER_ID, BAG_ID),
            items_by_id=items_by_id,
        )
        follow_up = classify_outfit_follow_up(
            "Swap the shoes and the bag.",
            active_outfit=active,
            history=_history_with_full_outfit(),
            wardrobe_items=items,
        )
        assert follow_up.kind == FollowUpKind.REPLACE_SLOT
        assert follow_up.completion_request is not None
        assert follow_up.completion_request.slot == "shoes"
        assert follow_up.completion_request.additional_slots == ("bag",)
        assert follow_up.completion_request.slots == ("shoes", "bag")

    def test_locked_dress_slot_status(self) -> None:
        dress = _item(RED_DRESS_ID, "Dresses", "Red Dress", color="red")
        active = build_active_outfit_from_items(
            (RED_DRESS_ID,),
            items_by_id={dress.id: dress},
        )
        statuses = active.slot_status_map()
        assert statuses["dress"].status == "locked"
        assert statuses["shoes"].status == "missing"
