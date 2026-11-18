"""Regression tests for luxury stylist behavior refinements."""

from uuid import UUID

from app.ai.persona.conversational_responses import is_conversational_closure_message
from app.ai.persona.identity_knowledge import resolve_personal_question
from app.ai.recommendation.outfit_follow_up import FollowUpKind, classify_outfit_follow_up, is_save_outfit_request
from app.ai.recommendation.outfit_intent_patterns import is_outfit_generation_request
from app.ai.recommendation.outfit_request_state import OutfitRequestStateMachine
from app.ai.recommendation.outfit_validator import validate_outfit_structure
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext


def _item(item_id: UUID, category: str, name: str) -> WardrobeItemContext:
    return WardrobeItemContext(id=item_id, name=name, category=category, color="navy")


DRESS = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
TOP = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
BOTTOM = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
SHOES = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")


class TestConversationalClosure:
    def test_thanks_after_outfit_is_closure_not_styling(self) -> None:
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
            ),
        ]
        assert is_conversational_closure_message(
            "Thank you Adèle, you're cool.",
            history=history,
            has_active_outfit=True,
        )

    def test_thanks_for_the_look_is_not_outfit_generation(self) -> None:
        assert not is_outfit_generation_request("Thanks for the look.")

    def test_build_outfit_still_detected(self) -> None:
        assert is_outfit_generation_request("Build me a blue outfit.")


class TestIdentityGuard:
    def test_styling_request_with_your_style_is_not_identity(self) -> None:
        assert resolve_personal_question("Build an outfit in your style.") is None

    def test_who_are_you_still_resolves(self) -> None:
        assert resolve_personal_question("Who are you?") is not None


class TestStructuralOutfitRules:
    def test_rejects_dress_with_top_and_bottom(self) -> None:
        pieces = (
            _item(DRESS, "Dresses", "Silk Dress"),
            _item(TOP, "Tops", "Blouse"),
            _item(BOTTOM, "Trousers", "Trousers"),
            _item(SHOES, "Loafers", "Loafers"),
        )
        valid, reasons = validate_outfit_structure(pieces, require_footwear=True)
        assert not valid
        assert "conflicting_core_garments" in reasons


class TestSaveOutfitFollowUp:
    def test_save_it_is_save_request(self) -> None:
        assert is_save_outfit_request("Save it.")

    def test_classifies_save_with_active_outfit(self) -> None:
        from app.ai.recommendation.active_outfit_state import ActiveOutfitState

        active = ActiveOutfitState(selected_items={"dress": DRESS})
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="Here is your look.",
                outfit_generated=True,
                generated_outfit_item_ids=[DRESS],
            ),
        ]
        follow_up = classify_outfit_follow_up(
            "Save it.",
            active_outfit=active,
            history=history,
        )
        assert follow_up.kind == FollowUpKind.SAVE_OUTFIT


class TestActiveOutfitIntentAnswer:
    def test_current_look_clears_pending_without_resetting_occasion(self) -> None:
        from app.ai.recommendation.outfit_request_state import OutfitRequestState

        state = OutfitRequestState(active=True, occasion="wedding", pending_field="active_outfit_intent")
        updated = OutfitRequestStateMachine._apply_pending_answer(state, "the current look", "active_outfit_intent")
        assert updated.pending_field is None
        assert updated.occasion == "wedding"

    def test_new_outfit_resets_consultation(self) -> None:
        from app.ai.recommendation.outfit_request_state import OutfitRequestState

        state = OutfitRequestState(active=True, occasion="wedding", pending_field="active_outfit_intent")
        updated = OutfitRequestStateMachine._apply_pending_answer(state, "new outfit", "active_outfit_intent")
        assert updated.active is False
