"""Tests for Adèle message polishing."""

from app.ai.persona.message_polisher import polish_assistant_message


def test_removes_banned_ai_phrasing() -> None:
    polished, repairs = polish_assistant_message(
        "Based on the information provided, this look works well."
    )
    assert "Based on the information provided" not in polished
    assert any("removed_phrase" in repair for repair in repairs)
