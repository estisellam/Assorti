"""Resolve calendar events into outfit occasion/dress-code hints."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from uuid import UUID

_ENGLISH_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "sept": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}

_WEEKDAY_INDEX: dict[str, int] = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}

_HEBREW_WEEKDAY_INDEX: dict[str, int] = {
    "ראשון": 6,
    "שני": 0,
    "שלישי": 1,
    "רביעי": 2,
    "חמישי": 3,
    "שישי": 4,
    "שבת": 5,
}

_TEMPORAL_PATTERN = re.compile(
    r"(?:"
    r"\b("
    r"tomorrow|tmrw|today|tonight|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday"
    r")\b"
    r"|מחר|היום|הלילה"
    r")",
    re.I,
)

_HEBREW_TOMORROW = re.compile(r"(?<!\w)מחר(?!\w)")
_HEBREW_TODAY = re.compile(r"(?<!\w)(?:היום|הלילה)(?!\w)")

_EVENT_PATTERN = re.compile(
    r"\b(calendar|scheduled|my\s+(?:event|meeting|appointment)|the\s+event)\b",
    re.I,
)

_ISO_DATE_PATTERN = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_NUMERIC_DATE_PATTERN = re.compile(r"\b(\d{1,2})[./-](\d{1,2})(?:[./-](\d{2,4}))?\b")
_MONTH_DAY_PATTERN = re.compile(
    r"\b("
    + "|".join(_ENGLISH_MONTHS)
    + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s+(\d{4}))?\b",
    re.I,
)
_FOR_TEMPORAL_PATTERN = re.compile(
    r"\b(?:for|on)\s+(today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
    re.I,
)


@dataclass(frozen=True)
class CalendarEventSnapshot:
    """Minimal calendar event fields needed for styling."""

    id: UUID
    title: str
    starts_at: datetime
    occasion: str
    dress_code: str | None = None
    location: str | None = None


@dataclass(frozen=True)
class CalendarStylingHint:
    """Occasion/dress-code resolved from a scheduled calendar event."""

    event_id: UUID
    title: str
    occasion: str
    dress_code: str | None
    event_date: date
    location: str | None = None

    @property
    def event_title(self) -> str:
        return self.title

    def editorial_note(self) -> str:
        when = self.event_date.isoformat()
        dress = f" Dress code: {self.dress_code}." if self.dress_code else ""
        place = f" Location: {self.location}." if self.location else ""
        return (
            f"The user is dressing for calendar event '{self.title}' on {when} "
            f"(occasion: {self.occasion}).{dress}{place} "
            "Do not ask what they are dressing for."
        )


def classify_occasion_type(occasion: str, *, title: str = "") -> str:
    """Map free-text occasion/title into a styling category label."""
    blob = f"{occasion} {title}".strip().lower()
    if any(token in blob for token in ("gym", "workout", "sport", "fitness", "yoga", "run", "training", "athletic")):
        return "Sport"
    if any(token in blob for token in ("wedding", "formal", "gala", "black tie", "black-tie", "cocktail")):
        return "Formal"
    if any(token in blob for token in ("work", "business", "office", "meeting", "client", "interview")):
        return "Formal"
    if any(token in blob for token in ("dinner", "date", "evening", "party", "night out")):
        return "Evening"
    if any(token in blob for token in ("casual", "weekend", "brunch", "everyday")):
        return "Casual"
    return "Casual"


def format_event_time_label(starts_at: datetime | None, *, all_day: bool = False) -> str:
    """Human-readable time label for prompt injection."""
    if starts_at is None or all_day:
        return "All day"
    aware = _ensure_aware(starts_at)
    hour = aware.hour % 12 or 12
    minute = aware.minute
    suffix = "AM" if aware.hour < 12 else "PM"
    return f"{hour}:{minute:02d} {suffix}"


def format_scheduled_events_prompt(
    events: list[object],
    target_date: date,
) -> str:
    """Format scheduled events for LLM styling context."""
    if not events:
        return ""
    date_label = target_date.strftime("%A, %b %d %Y")
    lines = [f"Scheduled Events for {date_label}:"]
    for event in events:
        title = getattr(event, "event_title", None) or getattr(event, "title", "Event")
        occasion_type = getattr(event, "occasion_type", None) or classify_occasion_type(
            str(getattr(event, "occasion", "")),
            title=str(title),
        )
        time_label = format_event_time_label(
            getattr(event, "starts_at", None),
            all_day=bool(getattr(event, "all_day", False)),
        )
        lines.append(f"- {title} (Occasion Type: {occasion_type}, Time: {time_label})")
    return "\n".join(lines)


def parse_styling_target_date(
    message: str,
    *,
    now: datetime | None = None,
) -> date | None:
    """Return the calendar day implied by the user message, if any."""
    current = _ensure_aware(now or datetime.now(timezone.utc))
    today = current.date()
    normalized = message.strip()
    if not normalized:
        return None
    lowered = normalized.lower()

    if re.search(r"\btomorrow|\btmrw\b", normalized, re.I) or _HEBREW_TOMORROW.search(normalized):
        return today + timedelta(days=1)
    if (
        re.search(r"\btonight\b|\btoday\b", normalized, re.I)
        or _HEBREW_TODAY.search(normalized)
    ):
        return today

    for_temporal = _FOR_TEMPORAL_PATTERN.search(lowered)
    if for_temporal:
        token = for_temporal.group(1).lower()
        if token in {"tomorrow", "tonight"}:
            return today + timedelta(days=1) if token == "tomorrow" else today
        if token == "today":
            return today
        if token in _WEEKDAY_INDEX:
            return _next_weekday(today, _WEEKDAY_INDEX[token])

    iso_match = _ISO_DATE_PATTERN.search(normalized)
    if iso_match:
        year, month, day = (int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        return date(year, month, day)

    month_day_match = _MONTH_DAY_PATTERN.search(normalized)
    if month_day_match:
        month_name = month_day_match.group(1).lower()
        day = int(month_day_match.group(2))
        year = int(month_day_match.group(3)) if month_day_match.group(3) else today.year
        month = _ENGLISH_MONTHS[month_name]
        return date(year, month, day)

    numeric_match = _NUMERIC_DATE_PATTERN.search(normalized)
    if numeric_match:
        first = int(numeric_match.group(1))
        second = int(numeric_match.group(2))
        year_raw = numeric_match.group(3)
        year = int(year_raw) if year_raw else today.year
        if year < 100:
            year += 2000
        if first > 12:
            day, month = first, second
        else:
            month, day = first, second
        return date(year, month, day)

    for name, weekday in _WEEKDAY_INDEX.items():
        if re.search(rf"\b{name}\b", lowered):
            return _next_weekday(today, weekday)

    for name, weekday in _HEBREW_WEEKDAY_INDEX.items():
        if name in normalized:
            return _next_weekday(today, weekday)

    if _EVENT_PATTERN.search(normalized) and _looks_like_outfit_request(normalized):
        return today
    if _looks_like_outfit_request(normalized) and _TEMPORAL_PATTERN.search(normalized):
        return parse_styling_target_date_from_temporal_token(normalized, today=today)
    return None


def parse_styling_target_date_from_temporal_token(message: str, *, today: date) -> date | None:
    """Resolve a date when temporal phrasing appears inside an outfit request."""
    lowered = message.lower()
    if "tomorrow" in lowered or "tmrw" in lowered or _HEBREW_TOMORROW.search(message):
        return today + timedelta(days=1)
    if "today" in lowered or "tonight" in lowered or _HEBREW_TODAY.search(message):
        return today
    for name, weekday in _WEEKDAY_INDEX.items():
        if re.search(rf"\b{name}\b", lowered):
            return _next_weekday(today, weekday)
    return None


def should_consult_calendar(message: str) -> bool:
    """Return True when the message likely refers to a dated or scheduled event."""
    if parse_styling_target_date(message) is not None:
        return True
    return bool(_TEMPORAL_PATTERN.search(message) or _EVENT_PATTERN.search(message))


def select_event_for_day(
    events: list[CalendarEventSnapshot],
    *,
    day: date,
) -> CalendarEventSnapshot | None:
    """Pick the earliest event that falls on the given local/UTC calendar day."""
    matching = [
        event
        for event in events
        if _ensure_aware(event.starts_at).date() == day
    ]
    if not matching:
        return None
    matching.sort(key=lambda event: _ensure_aware(event.starts_at))
    return matching[0]


def hint_from_event(event: CalendarEventSnapshot) -> CalendarStylingHint:
    """Map a calendar event into a readiness hint."""
    starts = _ensure_aware(event.starts_at)
    occasion = (event.occasion or "").strip() or "event"
    return CalendarStylingHint(
        event_id=event.id,
        title=event.title.strip() or "calendar event",
        occasion=occasion,
        dress_code=(event.dress_code or None),
        event_date=starts.date(),
        location=event.location,
    )


def _next_weekday(today: date, weekday: int) -> date:
    delta = (weekday - today.weekday()) % 7
    if delta == 0:
        return today
    return today + timedelta(days=delta)


def _looks_like_outfit_request(message: str) -> bool:
    return bool(
        re.search(
            r"\b(wear|outfit|look|style\s+me|dress\s+me|get\s+dressed|build\s+me)\b",
            message,
            re.I,
        )
    )


def _ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


__all__ = [
    "CalendarEventSnapshot",
    "CalendarStylingHint",
    "classify_occasion_type",
    "format_event_time_label",
    "format_scheduled_events_prompt",
    "hint_from_event",
    "parse_styling_target_date",
    "parse_styling_target_date_from_temporal_token",
    "select_event_for_day",
    "should_consult_calendar",
]
