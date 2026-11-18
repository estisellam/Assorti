"""Regression tests for outfit completion, complete outfits, and wardrobe-first slot filling."""

from uuid import UUID

from app.ai.recommendation.active_outfit_state import (
    ActiveOutfitState,
    build_active_outfit_from_items,
    restore_active_outfit,
    slot_for_category,
)
from app.ai.recommendation.outfit_completion import (
    is_outfit_completion_message,
    parse_outfit_completion,
)
from app.ai.recommendation.outfit_completeness import is_complete_outfit_request
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item
from app.ai.recommendation.outfit_slot_engine import complete_outfit_slot
from app.ai.recommendation.outfit_validator import validate_outfit_structure
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import parse_user_outfit_constraints
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    ConversationHistoryEntry,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.style_knowledge.style_detection import detect_style_from_message, resolve_style_from_conversation


def _item(
    item_id: UUID,
    *,
    category: str,
    name: str,
    color: str = "black",
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        tags=[],
    )


def _wardrobe(*items: WardrobeItemContext, history: list[ConversationHistoryEntry] | None = None) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=len(items)),
        wardrobe_items=list(items),
        conversation_history=history or [],
    )


DRESS_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
BEIGE_LOAFERS_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
WHITE_SNEAKERS_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
NAVY_TOP_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
TAN_TROUSERS_ID = UUID("eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee")
BLACK_BOOTS_ID = UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")


class TestCompleteOutfitGeneration:
    def test_complete_outfit_request_requires_footwear(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Blue Dress", color="Blue")
        valid, _ = validate_outfit_structure((dress,), require_footwear=True)
        assert not valid

    def test_complete_outfit_includes_dress_and_shoes(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Blue Dress", color="Blue")
        loafers = _item(BEIGE_LOAFERS_ID, category="Loafers", name="Beige Loafers", color="Beige")
        engine = RuleBasedOutfitCandidateEngine()
        constraints = parse_user_outfit_constraints(
            "Build me a complete casual outfit from my wardrobe.",
            wardrobe_items=[dress, loafers],
        )
        assert constraints.require_complete_outfit
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(dress, loafers),
            occasion="casual",
            season=None,
            style="casual",
            user_constraints=constraints,
            limit=1,
        )
        assert candidates
        assert DRESS_ID in candidates[0].item_ids
        assert BEIGE_LOAFERS_ID in candidates[0].item_ids

    def test_separates_outfit_includes_top_bottom_and_shoes(self) -> None:
        top = _item(NAVY_TOP_ID, category="Tops", name="Navy Blouse", color="Navy")
        bottom = _item(TAN_TROUSERS_ID, category="Trousers", name="Tan Trousers", color="Tan")
        shoes = _item(BEIGE_LOAFERS_ID, category="Loafers", name="Beige Loafers", color="Beige")
        engine = RuleBasedOutfitCandidateEngine()
        constraints = parse_user_outfit_constraints(
            "Create a complete outfit from my wardrobe.",
            wardrobe_items=[top, bottom, shoes],
        )
        candidates = engine.generate_candidates(
            wardrobe_context=_wardrobe(top, bottom, shoes),
            occasion="work",
            season=None,
            style="classic",
            user_constraints=constraints,
            limit=1,
        )
        assert candidates
        assert {NAVY_TOP_ID, TAN_TROUSERS_ID, BEIGE_LOAFERS_ID}.issubset(set(candidates[0].item_ids))

    def test_saved_outfit_state_contains_all_item_ids(self) -> None:
        items = [
            _item(DRESS_ID, category="Dresses", name="Blue Dress", color="Blue"),
            _item(BEIGE_LOAFERS_ID, category="Loafers", name="Beige Loafers", color="Beige"),
        ]
        state = build_active_outfit_from_items(
            (DRESS_ID, BEIGE_LOAFERS_ID),
            items_by_id={item.id: item for item in items},
            style="quiet_luxury",
            occasion="casual",
        )
        assert set(state.item_ids) == {DRESS_ID, BEIGE_LOAFERS_ID}
        assert "shoes" in state.selected_items


class TestOutfitCompletionRouting:
    def test_i_also_need_shoes_is_completion(self) -> None:
        assert is_outfit_completion_message("I also need shoes.")

    def test_add_bag_is_completion(self) -> None:
        assert is_outfit_completion_message("Add a bag.")

    def test_check_wardrobe_is_completion_not_shopping(self) -> None:
        assert is_outfit_completion_message("Check what I have that matches.")

    def test_completion_preserves_current_dress(self) -> None:
        active = ActiveOutfitState(
            selected_items={"dress": DRESS_ID},
            style="casual",
            occasion="casual",
        )
        request = parse_outfit_completion("I also need shoes.", active_outfit=active)
        assert request is not None
        assert request.slot == "shoes"
        assert request.wardrobe_only

    def test_show_another_shoe_option_requests_alternatives(self) -> None:
        active = ActiveOutfitState(
            selected_items={"dress": DRESS_ID, "shoes": BEIGE_LOAFERS_ID},
        )
        request = parse_outfit_completion("Show me another shoe option.", active_outfit=active)
        assert request is not None
        assert request.show_alternatives


class TestWardrobeFirstSlotCompletion:
    def test_owned_shoes_selected_before_shopping_language(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Blue Dress", color="Blue")
        loafers = _item(BEIGE_LOAFERS_ID, category="Loafers", name="Beige Loafers", color="Beige")
        sneakers = _item(WHITE_SNEAKERS_ID, category="Sneakers", name="White Sneakers", color="White")
        active = ActiveOutfitState(selected_items={"dress": DRESS_ID}, style="quiet_luxury")
        result = complete_outfit_slot(
            slot="shoes",
            active_outfit=active,
            wardrobe_items=[dress, loafers, sneakers],
            scoring_context=OutfitScoringContext(style="quiet_luxury", occasion="casual"),
        )
        assert result is not None
        assert not result.wardrobe_gap
        assert result.item_id == BEIGE_LOAFERS_ID

    def test_empty_footwear_produces_wardrobe_gap(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Blue Dress", color="Blue")
        active = ActiveOutfitState(selected_items={"dress": DRESS_ID})
        result = complete_outfit_slot(
            slot="shoes",
            active_outfit=active,
            wardrobe_items=[dress],
            scoring_context=OutfitScoringContext(style="casual"),
        )
        assert result is not None
        assert result.wardrobe_gap
        assert result.gap_suggestion

    def test_another_shoe_excludes_previous_pair(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Blue Dress", color="Blue")
        loafers = _item(BEIGE_LOAFERS_ID, category="Loafers", name="Beige Loafers", color="Beige")
        sneakers = _item(WHITE_SNEAKERS_ID, category="Sneakers", name="White Sneakers", color="White")
        active = ActiveOutfitState(
            selected_items={"dress": DRESS_ID, "shoes": BEIGE_LOAFERS_ID},
        )
        result = complete_outfit_slot(
            slot="shoes",
            active_outfit=active,
            wardrobe_items=[dress, loafers, sneakers],
            scoring_context=OutfitScoringContext(style="casual"),
            previous_slot_item_id=BEIGE_LOAFERS_ID,
        )
        assert result is not None
        assert result.item_id == WHITE_SNEAKERS_ID


class TestStyleInfluence:
    def test_quiet_luxury_prefers_neutral_loafers(self) -> None:
        loafers = _item(BEIGE_LOAFERS_ID, category="Loafers", name="Beige Loafers", color="Beige")
        sneakers = _item(WHITE_SNEAKERS_ID, category="Sneakers", name="White Sneakers", color="White")
        quiet_context = OutfitScoringContext(style="quiet_luxury")
        street_context = OutfitScoringContext(style="streetwear")
        assert score_item(loafers, quiet_context) > score_item(sneakers, quiet_context)
        assert score_item(sneakers, street_context) > score_item(loafers, street_context)

    def test_style_detection_from_natural_language(self) -> None:
        resolved = detect_style_from_message("I want an old money outfit.")
        assert resolved is not None
        assert resolved.primary_style == "old_money"

    def test_style_remembered_from_history(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me a quiet luxury outfit."),
        ]
        style = resolve_style_from_conversation("Make it more colorful.", history=history)
        assert style == "quiet_luxury"


class TestActiveOutfitPersistence:
    def test_restore_from_history(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Blue Dress", color="Blue")
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
                generated_outfit_item_ids=[DRESS_ID],
            ),
        ]
        restored = restore_active_outfit(
            session_state=None,
            history=history,
            wardrobe_items=[dress],
        )
        assert restored is not None
        assert restored.selected_items["dress"] == DRESS_ID

    def test_slot_mapping(self) -> None:
        assert slot_for_category("Loafers") == "shoes"
        assert slot_for_category("Dresses") == "dress"


class TestCompleteOutfitDetection:
    def test_detects_complete_outfit_phrase(self) -> None:
        assert is_complete_outfit_request("Help me build a complete outfit from my wardrobe today.")
