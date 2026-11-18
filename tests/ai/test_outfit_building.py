"""Tests for outfit readiness and deterministic outfit generation."""

from uuid import UUID

from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.recommendation.rule_based_engine import RuleBasedOutfitCandidateEngine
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
    name: str = "Item",
    color: str = "navy",
    season: str = "summer",
    occasion: str = "casual",
    tags: list[str] | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        season=season,
        occasion=occasion,
        tags=tags or [],
        is_favorite=False,
    )


def _empty_wardrobe_context(
    *,
    history: list[ConversationHistoryEntry] | None = None,
) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=0),
        conversation_history=history or [],
    )


class TestOutfitReadinessEvaluator:
    """Outfit readiness gating before generation."""

    def test_vague_request_requires_occasion(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        result = evaluator.evaluate(
            message="Build me an outfit",
            payload=MessageCreateRequest(content="Build me an outfit"),
            wardrobe_context=_empty_wardrobe_context(),
        )
        assert result.is_ready is False
        assert result.clarification_question is not None
        assert result.clarification_question.endswith("?")
        assert "occasion" in result.missing_fields

    def test_specific_request_is_ready(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        result = evaluator.evaluate(
            message="What should I wear to the office today?",
            payload=MessageCreateRequest(content="What should I wear to the office today?"),
            wardrobe_context=_empty_wardrobe_context(),
        )
        assert result.is_ready is True
        assert result.occasion == "work"

    def test_vague_with_occasion_from_history_still_needs_style(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        history = [
            ConversationHistoryEntry(
                role="assistant",
                content="What kind of occasion are we dressing for?",
            ),
            ConversationHistoryEntry(
                role="user",
                content="Dinner tonight",
            ),
        ]
        result = evaluator.evaluate(
            message="Build me an outfit",
            payload=MessageCreateRequest(content="Build me an outfit"),
            wardrobe_context=_empty_wardrobe_context(history=history),
        )
        assert result.is_ready is False
        assert result.occasion == "dinner"
        assert "boldness" in result.missing_fields

    def test_explicit_payload_fields_make_request_ready(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        result = evaluator.evaluate(
            message="Build me an outfit",
            payload=MessageCreateRequest(
                content="Build me an outfit",
                requested_occasion="work",
                requested_style="quiet luxury",
            ),
            wardrobe_context=_empty_wardrobe_context(),
        )
        assert result.is_ready is True
        assert result.occasion == "work"
        assert result.style == "quiet_luxury"

    def test_confirmation_with_history_is_ready(self) -> None:
        evaluator = OutfitReadinessEvaluator()
        history = [
            ConversationHistoryEntry(role="user", content="Build me an outfit"),
            ConversationHistoryEntry(role="assistant", content="What occasion?"),
            ConversationHistoryEntry(role="user", content="Wedding dinner"),
            ConversationHistoryEntry(role="assistant", content="What vibe are you after?"),
            ConversationHistoryEntry(role="user", content="Old money"),
        ]
        result = evaluator.evaluate(
            message="Yes, give me the look",
            payload=MessageCreateRequest(content="Yes, give me the look"),
            wardrobe_context=_empty_wardrobe_context(history=history),
        )
        assert result.is_ready is True
        assert result.occasion in {"wedding", "dinner"}
        assert result.style == "old_money"


class TestRuleBasedOutfitCandidateEngine:
    """Deterministic outfit assembly from owned items."""

    def test_generates_top_bottom_shoe_combination(self) -> None:
        top_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1")
        bottom_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2")
        shoe_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3")
        wardrobe_context = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=3),
            wardrobe_items=[
                _item(top_id, category="Top", name="Silk Blouse", tags=["quiet_luxury"]),
                _item(bottom_id, category="Trousers", name="Tailored Pants"),
                _item(shoe_id, category="Loafers", name="Leather Loafers"),
            ],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidate = engine.generate_best(
            wardrobe_context=wardrobe_context,
            occasion="work",
            season="summer",
            style="quiet_luxury",
        )
        assert candidate is not None
        assert set(candidate.item_ids) == {top_id, bottom_id, shoe_id}

    def test_only_uses_wardrobe_items(self) -> None:
        item_id = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1")
        wardrobe_context = WardrobeContext(
            intent=AdelleIntent.OUTFIT_RECOMMENDATION,
            user_preferences=UserPreferencesContext(),
            wardrobe_summary=WardrobeSummary(total_items=1),
            wardrobe_items=[_item(item_id, category="Top", name="Only Top")],
        )
        engine = RuleBasedOutfitCandidateEngine()
        candidate = engine.generate_best(
            wardrobe_context=wardrobe_context,
            occasion="casual",
            season=None,
            style=None,
        )
        assert candidate is None
