"""Sidebar navigation tests."""

from __future__ import annotations

from unittest.mock import Mock


def test_sidebar_includes_calendar_route(qapp) -> None:
    from main_window import MainWindow

    navigation = Mock()
    navigation.has_route.return_value = True
    navigation.set_content_host = Mock()
    navigation.navigate = Mock()
    navigation.get_cached_view.return_value = None
    navigation.register = Mock()

    session = Mock()
    session.current_user = {"display_name": "Test User", "email": "test@example.com"}
    session.access_token = None

    api_client = Mock()
    api_client.media_url.return_value = None

    window = MainWindow(
        session=session,
        navigation=navigation,
        api_client=api_client,
    )
    assert "calendar" in window._nav_buttons
    assert "analytics" in window._nav_buttons
    assert window._nav_buttons["calendar"].objectName() == "navButton"
