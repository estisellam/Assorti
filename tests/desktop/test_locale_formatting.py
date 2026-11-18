"""English locale formatting tests for the desktop client."""

from __future__ import annotations

import locale


def test_format_english_short_date_uses_english_month_names() -> None:
    """Conversation dates render in English regardless of Python locale."""
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")

    from shared.locale import format_english_short_date

    assert format_english_short_date("2026-07-29T10:00:00") == "Jul 29, 2026"
    assert format_english_short_date("2026-07-29T10:00:00Z") == "Jul 29, 2026"


def test_format_english_short_date_ignores_system_locale() -> None:
    """Hebrew OS locale must not leak into formatted conversation dates."""
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")

    from shared.locale import format_english_short_date

    original = locale.getlocale(locale.LC_TIME)
    try:
        for candidate in ("he_IL.UTF-8", "he_IL", "Hebrew"):
            try:
                locale.setlocale(locale.LC_TIME, candidate)
                break
            except locale.Error:
                continue
        else:
            pytest.skip("Hebrew locale unavailable on this system")

        assert format_english_short_date("2026-07-29T10:00:00") == "Jul 29, 2026"
    finally:
        if original != (None, None):
            locale.setlocale(locale.LC_TIME, original)


def test_format_english_time_uses_24_hour_clock() -> None:
    """Chat timestamps render as stable English clock values."""
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")

    from shared.locale import format_english_time

    assert format_english_time("2026-07-29T14:05:00") == "14:05"


def test_format_conversation_date_wrapper_uses_shared_locale_helper() -> None:
    """Stylist sidebar dates use the shared English formatter."""
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")

    from modules.stylist.view import _format_conversation_date

    assert _format_conversation_date("2026-07-29T10:00:00") == "Jul 29, 2026"
