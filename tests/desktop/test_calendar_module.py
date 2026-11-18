"""Desktop calendar module tests."""

from __future__ import annotations

from PySide6.QtCore import QTime
from PySide6.QtWidgets import QApplication, QPushButton


def _ensure_qt_app() -> QApplication:
    import sys

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def test_create_event_dialog_requires_title_and_occasion() -> None:
    _ensure_qt_app()
    from modules.calendar.event_dialog import CreateEventDialog

    dialog = CreateEventDialog(outfits=[])
    dialog.show()
    assert dialog.payload() is None
    assert dialog._title_error.isVisible()

    dialog._title_input.setText("Anniversary dinner")
    assert dialog.payload() is None
    assert dialog._occasion_error.isVisible()

    dialog._occasion_combo.setCurrentText("Evening")
    payload = dialog.payload()
    assert payload is not None
    assert payload["title"] == "Anniversary dinner"
    assert payload["occasion"] == "Evening"
    assert payload["all_day"] is True


def test_create_event_dialog_includes_optional_time() -> None:
    _ensure_qt_app()
    from modules.calendar.event_dialog import CreateEventDialog

    dialog = CreateEventDialog(outfits=[])
    dialog._title_input.setText("Gallery opening")
    dialog._occasion_combo.setCurrentText("Formal")
    dialog._include_time_check.setChecked(True)
    dialog._time_input.setTime(QTime(20, 30))
    payload = dialog.payload()
    assert payload is not None
    assert payload["all_day"] is False
    assert "T20:30" in payload["starts_at"]


def test_create_event_dialog_uses_english_locale() -> None:
    _ensure_qt_app()
    from PySide6.QtCore import QLocale

    from modules.calendar.event_dialog import CreateEventDialog

    dialog = CreateEventDialog(outfits=[])
    assert dialog._date_input.locale().language() == QLocale.Language.English
    assert dialog._time_input.locale().language() == QLocale.Language.English
    calendar = dialog._date_input.calendarWidget()
    assert calendar is not None
    assert calendar.locale().language() == QLocale.Language.English


def test_calendar_view_empty_state_has_create_cta() -> None:
    _ensure_qt_app()
    from modules.calendar.view import CalendarView

    view = CalendarView()
    view.show()
    view.set_events([])
    assert view._new_event_button is not None
    create_in_empty = view.findChild(QPushButton, "calendarCreateEventButton")
    assert create_in_empty is not None
