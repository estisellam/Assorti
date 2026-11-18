"""Desktop chat layout and welcome studio regression tests."""

from __future__ import annotations


def _ensure_qt_app():
    from PySide6.QtWidgets import QApplication
    import sys

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def test_suggested_prompts_do_not_overlap() -> None:
    """Suggested prompts stay as separate single-line rows."""
    _ensure_qt_app()
    from modules.stylist.quick_actions import SUGGESTED_PROMPTS
    from modules.stylist.widgets import SuggestedPromptList, SuggestedPromptRow

    for width in (360, 680, 980):
        panel = SuggestedPromptList(SUGGESTED_PROMPTS)
        panel.resize(width, 480)
        panel.show()
        rows = panel.findChildren(SuggestedPromptRow)
        assert len(rows) == len(SUGGESTED_PROMPTS)
        rects = [row.geometry() for row in rows]
        for left_index, left in enumerate(rects):
            for right in rects[left_index + 1 :]:
                assert not left.intersects(right), f"Prompt rows overlap at width={width}"


def test_welcome_studio_shows_portrait_and_prompts() -> None:
    """Welcome studio renders portrait, greeting, and suggested prompts."""
    _ensure_qt_app()
    from shared.widgets.adele_portrait_widget import AdelePortraitWidget

    from modules.stylist.widgets import SuggestedPromptRow, WelcomeStudioWidget

    welcome = WelcomeStudioWidget()
    welcome.resize(720, 820)
    welcome.show()
    assert welcome.findChild(AdelePortraitWidget, "adelePortrait") is not None
    from PySide6.QtWidgets import QLabel

    assert welcome.findChild(QLabel, "welcomeGreeting") is not None
    assert len(welcome.findChildren(SuggestedPromptRow)) >= 5


def test_suggested_prompts_use_line_icons_not_emoji() -> None:
    """Welcome prompts use Assorté line icons instead of emoji labels."""
    _ensure_qt_app()
    from modules.stylist.quick_actions import SUGGESTED_PROMPTS
    from modules.stylist.widgets import SuggestedPromptList
    from shared.widgets.line_icon import LineIcon

    panel = SuggestedPromptList(SUGGESTED_PROMPTS)
    panel.show()
    icons = panel.findChildren(LineIcon)
    assert len(icons) == len(SUGGESTED_PROMPTS)
    for prompt in SUGGESTED_PROMPTS:
        assert prompt.label == prompt.label.strip()
        assert not any(ord(char) > 127 for char in prompt.label[:1]), (
            f"Prompt label should not start with emoji: {prompt.label!r}"
        )


def test_conversation_ui_has_no_clarification_chips() -> None:
    """Follow-up suggestion chips stay hidden until fully interactive."""
    _ensure_qt_app()
    from modules.stylist.dto import StylistViewState
    from modules.stylist.view import StylistView
    from modules.stylist.widgets import ClarificationChipBar

    view = StylistView()
    view.render_state(
        StylistViewState(
            active_conversation_id="conv-1",
            clarification_field="follow_up",
            clarification_choices=[("Refine this look", "refine")],
        )
    )
    assert view.findChild(ClarificationChipBar) is None


def test_conversation_delete_button_is_visible() -> None:
    """Delete controls remain fully visible inside the sidebar row."""
    _ensure_qt_app()
    from PySide6.QtWidgets import QToolButton

    from modules.stylist.view import _ConversationRow

    row = _ConversationRow("conv-1")
    row.set_content(title="Evening look", message_count=3, updated_at="2026-01-01T12:00:00")
    row.resize(280, 56)
    row.show()
    delete = row.findChild(QToolButton, "conversationDeleteButton")
    assert delete is not None
    row.enterEvent(None)  # type: ignore[arg-type]
    assert delete.isVisible()
