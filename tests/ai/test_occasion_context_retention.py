"""Regression tests for multi-turn outfit consultation context retention."""

from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.recommendation.outfit_request_state import OutfitRequestStateMachine
from app.ai.recommendation.occasion_context import (
    assess_occasion_wardrobe_fit,
    extract_participant_role,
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
from uuid import uuid4


def _wardrobe_context(history: list[ConversationHistoryEntry]) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=5),
        conversation_history=history,
    )


class TestBridalConversationRetention:
    def test_extracts_bride_role_from_initial_request(self) -> None:
        message = "Build me an outfit for a wedding. I'm the bride."
        assert extract_participant_role(message) == "bride"

    def test_wardrobe_continuation_preserves_wedding_and_bride(self) -> None:
        history = [
            ConversationHistoryEntry(
                role="user",
                content="Build me an outfit for a wedding. I'm the bride.",
            ),
            ConversationHistoryEntry(
                role="assistant",
                content="Understated, or a touch more dramatic?",
                clarification_field="boldness",
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        assert state.occasion == "wedding"
        assert state.participant_role == "bride"
        assert state.dress_code == "bridal"
        assert state.pending_field == "boldness"

        updated = OutfitRequestStateMachine.apply_current_message(
            state,
            "Can you build the look from my wardrobe?",
        )
        assert updated.occasion == "wedding"
        assert updated.participant_role == "bride"
        assert updated.dress_code == "bridal"

    def test_dramatic_refines_style_without_erasing_bridal_context(self) -> None:
        history = [
            ConversationHistoryEntry(
                role="user",
                content="Build me an outfit for a wedding. I'm the bride.",
            ),
            ConversationHistoryEntry(
                role="assistant",
                content="Understated, or a touch more dramatic?",
                clarification_field="boldness",
            ),
            ConversationHistoryEntry(
                role="user",
                content="Can you build the look from my wardrobe?",
            ),
            ConversationHistoryEntry(
                role="assistant",
                content="Understated or dramatic?",
                clarification_field="boldness",
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        updated = OutfitRequestStateMachine.apply_current_message(state, "Dramatic.")
        assert updated.occasion == "wedding"
        assert updated.participant_role == "bride"
        assert updated.dress_code == "bridal"
        assert updated.creativity_level == 5
        assert updated.style == "editorial"

    def test_readiness_ready_with_dramatic_bridal_context(self) -> None:
        history = [
            ConversationHistoryEntry(
                role="user",
                content="Build me an outfit for a wedding. I'm the bride.",
            ),
            ConversationHistoryEntry(
                role="assistant",
                content="Understated or dramatic?",
                clarification_field="boldness",
            ),
            ConversationHistoryEntry(role="user", content="Dramatic."),
        ]
        result = OutfitReadinessEvaluator().evaluate(
            message="Dramatic.",
            payload=MessageCreateRequest(content="Dramatic."),
            wardrobe_context=_wardrobe_context(history),
        )
        assert result.is_ready is True
        assert result.occasion == "wedding"
        assert result.participant_role == "bride"
        assert result.dress_code == "bridal"
        assert result.creativity_level == 5

    def test_dramatic_does_not_become_occasion(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(
                role="assistant",
                content="What are we dressing for today?",
                clarification_field="occasion",
            ),
            ConversationHistoryEntry(role="user", content="Wedding."),
            ConversationHistoryEntry(
                role="assistant",
                content="Understated or dramatic?",
                clarification_field="boldness",
            ),
        ]
        state = OutfitRequestStateMachine.build_from_history(history)
        updated = OutfitRequestStateMachine.apply_current_message(state, "Dramatic.")
        assert updated.occasion == "wedding"
        assert updated.occasion != "dramatic"


class TestBridalWardrobeGap:
    def test_casual_wardrobe_reports_bridal_gap(self) -> None:
        items = [
            WardrobeItemContext(
                id=uuid4(),
                name="Colorful Stripe Dress",
                category="Dresses",
                color="multi",
                tags=[],
            ),
            WardrobeItemContext(
                id=uuid4(),
                name="Sneakers",
                category="Sneakers",
                color="white",
                tags=[],
            ),
        ]
        assessment = assess_occasion_wardrobe_fit(
            participant_role="bride",
            dress_code="bridal",
            wardrobe_items=items,
        )
        assert assessment is not None
        assert assessment.is_suitable is False
        assert assessment.reason == "no_bridal_wardrobe_match"
