"""Tests for calendar-aware outfit date parsing."""

from datetime import date, datetime, timezone

from app.ai.recommendation.calendar_styling import (
    parse_styling_target_date,
    should_consult_calendar,
)


def test_parse_english_today_and_tomorrow() -> None:
    now = datetime(2026, 8, 30, 15, 0, tzinfo=timezone.utc)
    assert parse_styling_target_date("What should I wear today?", now=now) == date(2026, 8, 30)
    assert parse_styling_target_date("What should I wear tomorrow?", now=now) == date(2026, 8, 31)


def test_parse_build_me_for_tomorrow_and_friday() -> None:
    now = datetime(2026, 8, 30, 15, 0, tzinfo=timezone.utc)  # Sunday
    assert parse_styling_target_date("Build me an outfit for tomorrow", now=now) == date(2026, 8, 31)
    assert parse_styling_target_date("Outfit for Friday", now=now) == date(2026, 9, 4)


def test_classify_occasion_type_for_sport_and_formal() -> None:
    from app.ai.recommendation.calendar_styling import classify_occasion_type

    assert classify_occasion_type("Fitness", title="Gym workout") == "Sport"
    assert classify_occasion_type("Work", title="Business meeting") == "Formal"


def test_format_scheduled_events_prompt() -> None:
    from app.ai.recommendation.calendar_styling import format_scheduled_events_prompt
    from app.ai.schemas.wardrobe_context import CalendarEventContext
    from uuid import uuid4

    events = [
        CalendarEventContext(
            event_id=uuid4(),
            event_title="Gym workout",
            occasion="Fitness",
            event_date=date(2026, 8, 31),
            occasion_type="Sport",
        ),
        CalendarEventContext(
            event_id=uuid4(),
            event_title="Business meeting",
            occasion="Work",
            event_date=date(2026, 8, 31),
            occasion_type="Formal",
        ),
    ]
    prompt = format_scheduled_events_prompt(events, date(2026, 8, 31))
    assert "Scheduled Events for" in prompt
    assert "Gym workout" in prompt
    assert "Occasion Type: Sport" in prompt
    assert "Business meeting" in prompt
    assert "Occasion Type: Formal" in prompt


def test_parse_hebrew_today_and_tomorrow() -> None:
    now = datetime(2026, 8, 30, 15, 0, tzinfo=timezone.utc)
    assert parse_styling_target_date("מה ללבוש היום", now=now) == date(2026, 8, 30)
    assert parse_styling_target_date("מה ללבוש מחר", now=now) == date(2026, 8, 31)


def test_should_consult_calendar_for_temporal_tokens() -> None:
    assert should_consult_calendar("outfit for tomorrow")
    assert should_consult_calendar("מה ללבוש מחר")
    assert not should_consult_calendar("hello there")
