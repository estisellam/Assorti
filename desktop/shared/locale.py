"""English locale configuration for the Assorté desktop client."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QDate, QDateTime, QLocale, QTime, Qt
from PySide6.QtWidgets import QApplication, QDateEdit, QTimeEdit

ENGLISH_SHORT_DATE_FORMAT = "MMM d, yyyy"
ENGLISH_TIME_FORMAT = "HH:mm"


def english_locale() -> QLocale:
    """Return the application-wide English locale."""
    return QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)


def configure_english_locale(application: QApplication) -> None:
    """Force English formatting across Qt widgets regardless of OS locale."""
    locale = english_locale()
    QLocale.setDefault(locale)
    application.setLayoutDirection(Qt.LayoutDirection.LeftToRight)


def apply_english_locale_to_date_edit(date_edit: QDateEdit) -> None:
    """Ensure date fields and their calendar popups render in English."""
    locale = english_locale()
    date_edit.setLocale(locale)
    calendar = date_edit.calendarWidget()
    if calendar is not None:
        calendar.setLocale(locale)
        calendar.setFirstDayOfWeek(Qt.DayOfWeek.Monday)


def apply_english_locale_to_time_edit(time_edit: QTimeEdit) -> None:
    """Ensure time fields use English AM/PM labels."""
    time_edit.setLocale(english_locale())


def parse_iso_datetime(value: str) -> datetime | None:
    """Parse an ISO-8601 timestamp used by Assorté APIs."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def format_english_datetime(value: datetime, pattern: str) -> str:
    """Format a datetime using the application English locale."""
    qdatetime = QDateTime(
        QDate(value.year, value.month, value.day),
        QTime(value.hour, value.minute, value.second),
    )
    return english_locale().toString(qdatetime, pattern)


def format_english_short_date(value: str) -> str:
    """Format an ISO timestamp as an English short date (for example, Jul 29, 2026)."""
    parsed = parse_iso_datetime(value)
    if parsed is None:
        return value[:10] if value else ""
    return format_english_datetime(parsed, ENGLISH_SHORT_DATE_FORMAT)


def format_english_time(value: str) -> str:
    """Format an ISO timestamp as a 24-hour English clock time."""
    parsed = parse_iso_datetime(value)
    if parsed is None:
        return ""
    return format_english_datetime(parsed, ENGLISH_TIME_FORMAT)
