"""Tests for shopping recommendation readiness."""

from app.ai.recommendation.shopping_readiness import ShoppingReadinessEvaluator
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, UserPreferencesContext, WardrobeContext, WardrobeSummary


def _evaluator() -> ShoppingReadinessEvaluator:
    return ShoppingReadinessEvaluator()


def _context(
    *,
    history: list[ConversationHistoryEntry] | None = None,
) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.SHOPPING_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=10),
        conversation_history=history or [],
    )


class TestShoppingReadinessEvaluator:
    def test_general_shopping_request_is_ready(self) -> None:
        result = _evaluator().evaluate(
            message="What should I buy next?",
            payload=MessageCreateRequest(content="What should I buy next?"),
            wardrobe_context=_context(),
        )
        assert result.is_ready is True
        assert result.shopping_goal == "wardrobe_balance"
        assert result.clarification_field is None

    def test_wardrobe_balance_request_is_ready(self) -> None:
        result = _evaluator().evaluate(
            message="What should I buy next to improve my wardrobe balance?",
            payload=MessageCreateRequest(
                content="What should I buy next to improve my wardrobe balance?",
            ),
            wardrobe_context=_context(),
        )
        assert result.is_ready is True
        assert result.shopping_goal == "wardrobe_balance"

    def test_specific_category_is_ready(self) -> None:
        result = _evaluator().evaluate(
            message="I need a blazer for work interviews.",
            payload=MessageCreateRequest(content="I need a blazer for work interviews."),
            wardrobe_context=_context(),
        )
        assert result.is_ready is True
        assert result.shopping_goal == "outerwear"
        assert result.occasion == "work"

    def test_wardrobe_gaps_request_is_ready(self) -> None:
        result = _evaluator().evaluate(
            message="What wardrobe gaps should I prioritize when shopping?",
            payload=MessageCreateRequest(
                content="What wardrobe gaps should I prioritize when shopping?",
            ),
            wardrobe_context=_context(),
        )
        assert result.is_ready is True

    def test_occasion_without_piece_asks_shopping_goal(self) -> None:
        result = _evaluator().evaluate(
            message="I need something for a wedding.",
            payload=MessageCreateRequest(content="I need something for a wedding."),
            wardrobe_context=_context(),
        )
        assert result.is_ready is False
        assert result.occasion == "wedding"
        assert result.clarification_field == "shopping_goal"

    def test_follow_up_answer_from_history_is_ready(self) -> None:
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="What are you hoping to find — a specific piece or a wardrobe gap?",
            ),
        ]
        result = _evaluator().evaluate(
            message="A tailored blazer",
            payload=MessageCreateRequest(content="A tailored blazer"),
            wardrobe_context=_context(history=history),
        )
        assert result.is_ready is True
