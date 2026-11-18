"""Tests for luxury stylist presentation helpers."""

from __future__ import annotations


def test_format_style_label_never_shows_very_bolder() -> None:
    from modules.stylist.presentation import format_style_label

    assert format_style_label("very_bolder") == "Very Bold"
    assert format_style_label("very_bold") == "Very Bold"


def test_build_outfit_title_for_bold_wedding() -> None:
    from modules.stylist.presentation import build_outfit_title

    title = build_outfit_title(style_label="very_bolder", occasion="wedding")
    assert title == "Very Bold Wedding Look"
    assert "Bolder" not in title


def test_build_wardrobe_gap_recommendation_is_actionable() -> None:
    from modules.stylist.presentation import build_wardrobe_gap_recommendation

    title, recommendation, action_label, action_prompt = build_wardrobe_gap_recommendation(
        {"gap_type": "missing_formal_wear", "description": "Missing Formal Wear"}
    )
    assert "Missing Formal Wear" not in title
    assert "blazer" in recommendation.lower() or "trousers" in recommendation.lower()
    assert action_label is None or isinstance(action_label, str)


def test_present_assistant_message_deduplicates_wardrobe_analysis() -> None:
    from modules.stylist.presentation import present_assistant_message

    intro = present_assistant_message(
        "You are missing formal wear and your colors are imbalanced. Consider navy pieces.",
        {
            "wardrobe_gaps": {
                "gaps": [
                    {"gap_type": "missing_formal_wear", "description": "Missing formal wear"},
                    {"gap_type": "color_imbalance", "description": "Too much black"},
                ]
            }
        },
        items_by_id={},
    )
    assert intro == "I found two improvements that would make your wardrobe more versatile."
    assert "missing formal" not in intro.lower()


def test_editorial_outfit_intro_replaces_generic_lead() -> None:
    from modules.stylist.presentation import present_assistant_message

    intro = present_assistant_message(
        "I'd go with this look. It's elegant and effortless.",
        {
            "generated_outfit": {
                "item_ids": ["item-1"],
                "style_label": "very_bolder",
                "occasion": "wedding",
            }
        },
        items_by_id={"item-1": {"name": "Blazer", "category_name": "Jacket"}},
    )
    assert "I'd go with this look" not in intro
    assert "wedding" in intro.lower()


def test_build_garment_stylist_note_reads_naturally() -> None:
    from modules.stylist.presentation import build_garment_stylist_note

    note = build_garment_stylist_note(
        {
            "name": "Zebra Heels",
            "color": "Black",
            "category_name": "Shoes",
        }
    )
    assert "zebra heels" in note.lower()
    assert "score" not in note.lower()


def test_build_outfit_summary_bullets_from_principles() -> None:
    from modules.stylist.presentation import build_outfit_summary_bullets

    bullets = build_outfit_summary_bullets(
        {
            "occasion": "wedding",
            "applied_principles": ["Statement Piece Balance", "Analogous Harmony"],
            "item_ids": ["item-1", "item-2", "item-3"],
        },
        items_by_id={
            "item-1": {"name": "Blazer", "category_name": "Jacket", "color": "Navy"},
            "item-2": {"name": "Zebra Heels", "category_name": "Shoes", "color": "Black"},
            "item-3": {"name": "Neutral Skirt", "category_name": "Skirt", "color": "Beige"},
        },
    )
    assert bullets
    assert len(bullets) <= 3
    assert any("jacket" in bullet.lower() or "tailored" in bullet.lower() for bullet in bullets)
    assert any("zebra" in bullet.lower() for bullet in bullets)
    assert all("analogous" not in bullet.lower() for bullet in bullets)
    assert all("llm" not in bullet.lower() for bullet in bullets)


def test_wants_detailed_explanation() -> None:
    from modules.stylist.presentation import wants_detailed_explanation

    assert wants_detailed_explanation("Explain why you chose this outfit.")
    assert wants_detailed_explanation("Why did you choose this look?")
    assert not wants_detailed_explanation("Build me an outfit for tonight.")


def test_technical_explanation_is_filtered() -> None:
    from modules.stylist.presentation import build_item_explanation_lines

    lines = build_item_explanation_lines(
        {"explanation": "Selected via LLM_REASONING with engine score 0.91."}
    )
    assert lines == [
        "Selected because it complements your wardrobe and the occasion beautifully."
    ]


def test_conversation_profile_serializes_preferences() -> None:
    from modules.stylist.conversation_profile import ConversationProfile

    profile = ConversationProfile()
    profile.apply_chip("occasion", value="wedding")
    profile.apply_chip("boldness", value=5)
    payload = profile.to_message_payload()
    assert payload["requested_occasion"] == "wedding"
    assert payload["creativity_level"] == 5


def test_quick_prompts_hidden_after_first_message() -> None:
    """Welcome state disappears once a conversation has messages."""
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")

    from PySide6.QtWidgets import QApplication
    from modules.stylist.dto import MessageState, StylistViewState
    from modules.stylist.view import StylistView

    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    view = StylistView()
    empty_state = StylistViewState(active_conversation_id="conv-1")
    view.render_state(empty_state)
    assert view._center_stack.currentWidget() is view._welcome_studio

    view._showing_welcome = False
    with_messages = StylistViewState(
        active_conversation_id="conv-1",
        messages=[
            MessageState(
                id="1",
                role="user",
                content="Wedding",
                created_at="2026-07-28T12:00:00",
            )
        ],
    )
    view.render_state(with_messages)
    assert view._center_stack.currentWidget() is view._messages_scroll


def test_widget_hides_scores_for_end_users(monkeypatch) -> None:
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")
    monkeypatch.delenv("ASSORTI_DEVELOPER_MODE", raising=False)

    from PySide6.QtWidgets import QApplication, QLabel
    from modules.stylist import presentation
    from modules.stylist.widgets import GeneratedOutfitCard

    presentation.DEVELOPER_MODE = False

    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    card = GeneratedOutfitCard(
        {
            "item_ids": ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"],
            "overall_score": 0.92,
            "confidence": 0.88,
            "style_label": "very_bolder",
            "occasion": "wedding",
            "applied_principles": ["Statement Piece Balance"],
        },
        {
            "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa": {
                "name": "Blazer",
                "category_name": "Jacket",
                "color": "Navy",
            }
        },
        media_url_resolver=lambda _path: None,
        media_loader=lambda _url: b"",
    )

    score_labels = card.findChildren(QLabel, "cardScores")
    assert score_labels == []
    piece_labels = card.findChildren(QLabel, "cardPieceName")
    assert piece_labels == []
    summary_bullets = card.findChildren(QLabel, "summaryBullet")
    assert summary_bullets
    assert len(summary_bullets) <= 3


def test_generated_outfit_card_shows_selected_pieces_in_detail_mode(monkeypatch) -> None:
    pytest = __import__("pytest")
    pytest.importorskip("PySide6")
    monkeypatch.delenv("ASSORTI_DEVELOPER_MODE", raising=False)

    from PySide6.QtWidgets import QApplication, QLabel
    from modules.stylist import presentation
    from modules.stylist.widgets import GeneratedOutfitCard

    presentation.DEVELOPER_MODE = False

    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    card = GeneratedOutfitCard(
        {
            "item_ids": ["item-1"],
            "applied_principles": ["Analogous Harmony"],
        },
        {
            "item-1": {
                "name": "Blazer",
                "category_name": "Jacket",
                "color": "Navy",
            }
        },
        media_url_resolver=lambda _path: None,
        media_loader=lambda _url: b"",
        detail_mode=True,
    )

    piece_labels = card.findChildren(QLabel, "cardPieceName")
    assert len(piece_labels) == 1
    assert "Blazer" in piece_labels[0].text()
    description_labels = card.findChildren(QLabel, "cardPieceDescription")
    assert len(description_labels) == 1
