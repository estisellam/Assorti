from pathlib import Path

ROOT = Path("mobile/src")


def test_new_chat_does_not_reuse_latest_conversation() -> None:
    chat = (ROOT / "screens/ChatScreen.tsx").read_text()
    assert "chat.newChat" in chat
    assert "createConversation" in chat
    assert "listed.items[0]" not in chat
    assert "assorti_active_conversation" in chat


def test_english_locale_file_covers_core_screens() -> None:
    en = (ROOT / "locales/en.json").read_text()
    he = (ROOT / "locales/he.json").read_text()
    for key in ('"newChat"', '"additionalColors"', '"errors"', '"language"'):
        assert key in en
        assert key in he


def test_product_policy_is_english_only() -> None:
    i18n = (ROOT / "locales/i18n.ts").read_text()
    assert 'supportedLngs: ["en"]' in i18n
    assert "I18nManager.allowRTL(false)" in i18n


def test_chat_sends_app_locale_not_message_script() -> None:
    api = (ROOT / "api/index.ts").read_text()
    assert 'locale: "en"' in api
    assert "detectMessageLocale(content)" not in api
    card = (ROOT / "components/chat/OutfitRecommendationCard.tsx").read_text()
    assert "i18n.language" in card
    assert "detectLanguage(copy)" not in card
