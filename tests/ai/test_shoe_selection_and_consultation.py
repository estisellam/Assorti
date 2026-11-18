"""Regression tests for shoe selection and consultation state flow."""

from uuid import UUID, uuid4

from app.ai.recommendation.outfit_completion_explainer import explain_slot_completion
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item
from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator, _consultation_history_window
from app.ai.recommendation.outfit_request_state import OutfitRequestStateMachine
from app.ai.recommendation.outfit_retry import (
    merge_outfit_state_with_session,
    persist_outfit_consultation,
)
from app.ai.recommendation.outfit_slot_engine import SlotCandidateScore, complete_outfit_slot
from app.ai.recommendation.outfit_validator import category_bucket
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
from app.ai.recommendation.user_outfit_constraints import (
    UserOutfitConstraints,
    candidate_satisfies_constraints,
    parse_user_outfit_constraints,
)
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import (
    ConversationHistoryEntry,
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)


def _item(
    item_id: UUID,
    *,
    category: str,
    name: str,
    color: str = "beige",
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
    )


DRESS_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
LOAFERS_ID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
HEELS_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
SNEAKERS_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")


class TestNoHeelsConstraint:
    def test_no_heels_allows_flats_and_loafers(self) -> None:
        constraints = parse_user_outfit_constraints(
            "Build me an outfit with no heels.",
            wardrobe_items=[],
        )
        assert constraints.no_heels
        assert "shoe" not in constraints.excluded_categories
        items_by_id = {
            LOAFERS_ID: _item(LOAFERS_ID, category="Loafers", name="Beige Loafers"),
            HEELS_ID: _item(HEELS_ID, category="Heels", name="Nude Pumps"),
        }
        assert candidate_satisfies_constraints(
            (LOAFERS_ID,),
            constraints=constraints,
            items_by_id=items_by_id,
        )
        assert not candidate_satisfies_constraints(
            (HEELS_ID,),
            constraints=constraints,
            items_by_id=items_by_id,
        )

    def test_no_heels_engine_selects_loafers_over_pumps(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Navy Dress", color="navy")
        loafers = _item(LOAFERS_ID, category="Loafers", name="Beige Loafers")
        heels = _item(HEELS_ID, category="Heels", name="Nude Pumps")
        wardrobe = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[dress, loafers, heels],
        )
        constraints = parse_user_outfit_constraints(
            "Build a complete outfit with no heels.",
            wardrobe_items=[dress, loafers, heels],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidates = engine.generate_candidates(
            wardrobe_context=wardrobe,
            occasion="wedding",
            season="spring",
            style="classic",
            user_constraints=constraints,
            limit=1,
        )
        assert candidates
        assert LOAFERS_ID in candidates[0].item_ids
        assert HEELS_ID not in candidates[0].item_ids


class TestShoeCategoryDetection:
    def test_detects_shoes_from_item_name_when_category_is_generic(self) -> None:
        assert category_bucket("Accessories", "White Sneakers") == "shoe"

    def test_slot_completion_scores_all_owned_shoes(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Blue Dress", color="blue")
        loafers = _item(LOAFERS_ID, category="Loafers", name="Beige Loafers")
        sneakers = _item(SNEAKERS_ID, category="Accessories", name="White Sneakers", color="white")
        from app.ai.recommendation.active_outfit_state import ActiveOutfitState

        active = ActiveOutfitState(selected_items={"dress": DRESS_ID}, style="classic", occasion="wedding")
        result = complete_outfit_slot(
            slot="shoes",
            active_outfit=active,
            wardrobe_items=[dress, loafers, sneakers],
            scoring_context=OutfitScoringContext(style="classic", occasion="wedding"),
        )
        assert result is not None
        assert not result.wardrobe_gap
        assert len(result.candidate_scores) == 2
        assert result.item_id in {LOAFERS_ID, SNEAKERS_ID}


class TestShoeScoringTransparency:
    def test_gap_message_lists_candidate_scores(self) -> None:
        dress = _item(DRESS_ID, category="Dresses", name="Blue Dress", color="blue")
        message = explain_slot_completion(
            slot="shoes",
            selected_item=None,
            outfit_items=[dress],
            style="classic",
            occasion="wedding",
            alternatives=(),
            items_by_id={dress.id: dress},
            wardrobe_gap=True,
            candidate_scores=(
                SlotCandidateScore(
                    item_id=HEELS_ID,
                    item_name="Red Heels",
                    score=1.2,
                    rejected=True,
                    rejection_reason="missing_core_garments",
                ),
            ),
        )
        assert "Red Heels" in message
        assert "scored" in message or "ruled out" in message


class TestConsultationStateFlow:
    def test_blue_outfit_wedding_classic_progression(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me a blue outfit."),
            ConversationHistoryEntry(
                role="assistant",
                content="What are we dressing for today?",
                clarification_field="occasion",
            ),
            ConversationHistoryEntry(role="user", content="Wedding."),
            ConversationHistoryEntry(
                role="assistant",
                content="Classic or something a little bolder?",
                clarification_field="boldness",
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        assert state.occasion == "wedding"
        assert state.pending_field == "boldness"

        updated = OutfitRequestStateMachine.apply_current_message(state, "Classic.")
        assert updated.style == "classic"
        assert updated.pending_field is None

        wardrobe_context = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            conversation_history=[*history, ConversationHistoryEntry(role="user", content="Classic.")],
        )
        result = OutfitReadinessEvaluator().evaluate(
            message="Classic.",
            payload=MessageCreateRequest(content="Classic."),
            wardrobe_context=wardrobe_context,
        )
        assert result.is_ready is True
        assert result.occasion == "wedding"
        assert result.style == "classic"
        assert "occasion" not in result.missing_fields

    def test_new_outfit_request_resets_previous_occasion(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit for work"),
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        updated = OutfitRequestStateMachine.apply_current_message(
            state,
            "Build me a blue outfit.",
        )
        assert updated.active is True
        assert updated.occasion != "work"
        assert "blue" in updated.constraints

    def test_consultation_persists_in_session_state(self) -> None:
        from app.ai.recommendation.outfit_request_state import OutfitRequestState

        state = OutfitRequestState(
            active=True,
            occasion="wedding",
            style="classic",
            pending_field="style",
        )
        session = persist_outfit_consultation(None, state)
        restored = merge_outfit_state_with_session(OutfitRequestState(), session)
        assert restored.occasion == "wedding"
        assert restored.style == "classic"
        assert restored.pending_field == "style"

    def test_consultation_history_window_resets_after_generated_outfit(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit for work"),
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
            ),
            ConversationHistoryEntry(role="user", content="Build me a blue outfit."),
        ]
        window = _consultation_history_window(history)
        assert len(window) == 1
        assert window[0].content == "Build me a blue outfit."
