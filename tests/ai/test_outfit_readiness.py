"""Tests for smarter outfit readiness evaluation."""

from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary


def _evaluator() -> OutfitReadinessEvaluator:
    return OutfitReadinessEvaluator()


def _context() -> WardrobeContext:
    from app.ai.schemas.intent import AdelleIntent

    return WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=10),
    )


class TestOutfitReadinessEvaluator:
    def test_evaluate_builds_outfit_request_state_without_name_error(self) -> None:
        result = _evaluator().evaluate(
            message="Build me an outfit for a wedding.",
            payload=MessageCreateRequest(content="Build me an outfit for a wedding."),
            wardrobe_context=_context(),
        )
        assert result.occasion == "wedding"

    def test_bold_dinner_request_is_ready_without_occasion_question(self) -> None:
        result = _evaluator().evaluate(
            message="Build me something bold for dinner.",
            payload=MessageCreateRequest(content="Build me something bold for dinner."),
            wardrobe_context=_context(),
        )
        assert result.is_ready
        assert result.occasion == "dinner"
        assert result.style == "bold"

    def test_colorful_vacation_request_skips_season_question(self) -> None:
        result = _evaluator().evaluate(
            message="I want something colorful for my vacation.",
            payload=MessageCreateRequest(content="I want something colorful for my vacation."),
            wardrobe_context=_context(),
        )
        assert result.is_ready
        assert result.occasion == "vacation"
        assert result.style == "colorful"

    def test_vague_vacation_request_asks_season(self) -> None:
        result = _evaluator().evaluate(
            message="Outfit for my vacation.",
            payload=MessageCreateRequest(content="Outfit for my vacation."),
            wardrobe_context=_context(),
        )
        assert result.is_ready is False
        assert result.missing_fields == ("season",)
        assert result.occasion == "vacation"

    def test_color_only_outfit_request_is_ready_without_occasion_question(self) -> None:
        result = _evaluator().evaluate(
            message="Build me an outfit color pink",
            payload=MessageCreateRequest(content="Build me an outfit color pink"),
            wardrobe_context=_context(),
        )
        assert result.is_ready
        assert result.occasion == "casual"

    def test_calendar_event_makes_temporal_request_ready(self) -> None:
        from datetime import date
        from uuid import uuid4

        from app.ai.schemas.wardrobe_context import CalendarEventContext

        context = _context()
        context.calendar_event = CalendarEventContext(
            event_id=uuid4(),
            event_title="Client dinner",
            occasion="Work",
            dress_code="Business",
            event_date=date(2026, 8, 31),
        )
        result = _evaluator().evaluate(
            message="What should I wear tomorrow?",
            payload=MessageCreateRequest(content="What should I wear tomorrow?"),
            wardrobe_context=context,
        )
        assert result.is_ready
        assert result.occasion == "work"
        assert result.dress_code == "Business"

    def test_english_school_outfit_is_ready_without_occasion_question(self) -> None:
        result = _evaluator().evaluate(
            message="Build me an outfit for school.",
            payload=MessageCreateRequest(content="Build me an outfit for school.", locale="en"),
            wardrobe_context=_context(),
        )
        assert result.is_ready
        assert result.occasion == "school"
        assert result.clarification_question is None
        assert result.missing_fields == ()

    def test_hebrew_school_outfit_is_ready(self) -> None:
        result = _evaluator().evaluate(
            message="תבני לי לוק לבית ספר",
            payload=MessageCreateRequest(content="תבני לי לוק לבית ספר", locale="he"),
            wardrobe_context=_context(),
        )
        assert result.is_ready
        assert result.occasion == "school"
        assert result.clarification_question is None
