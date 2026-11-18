from pathlib import Path

ROOT = Path("mobile/src")


def test_english_locale_owns_ltr_even_when_device_can_be_rtl() -> None:
    bootstrap = (ROOT / "bootstrap/rtl.ts").read_text()
    i18n = (ROOT / "locales/i18n.ts").read_text()
    direction = (ROOT / "locales/direction.ts").read_text()
    accessible_text = (ROOT / "components/ui/AccessibleText.tsx").read_text()
    chat = (ROOT / "screens/ChatScreen.tsx").read_text()

    assert "I18nManager.allowRTL(false)" in bootstrap
    assert "forceRTL(true)" not in bootstrap
    assert "I18nManager.forceRTL(false)" in i18n
    assert 'language?.startsWith("he") ? "rtl" : "ltr"' in direction
    assert "getLocaleDirection(i18n.language)" in accessible_text
    assert "appDirection = getLocaleDirection(i18n.language)" in chat


def test_hebrew_locale_owns_rtl_even_when_device_is_ltr() -> None:
    header = (ROOT / "components/ui/ScreenHeader.tsx").read_text()
    quick_actions = (ROOT / "components/chat/QuickActionBar.tsx").read_text()

    assert "isRtlLocale(i18n.language)" in header
    assert "getLocaleDirection(i18n.language)" in quick_actions
    assert 'flexDirection: isRtl ? "row-reverse" : "row"' in quick_actions


def test_english_product_punctuation_uses_ltr_writing_direction() -> None:
    en = (ROOT / "locales/en.json").read_text()
    accessible_text = (ROOT / "components/ui/AccessibleText.tsx").read_text()
    chat = (ROOT / "screens/ChatScreen.tsx").read_text()

    assert '"welcomeHello": "What are we wearing today?"' in en
    assert "human stylist." in en
    assert "writingDirection: direction" in accessible_text
    assert "writingDirection: appDirection" in chat


def test_quick_actions_wrap_inside_small_viewports_and_long_labels() -> None:
    quick_actions = (ROOT / "components/chat/QuickActionBar.tsx").read_text()

    assert "ScrollView" not in quick_actions
    assert 'width: "100%"' in quick_actions
    assert 'flexWrap: "wrap"' in quick_actions
    assert 'flexBasis: "48%"' in quick_actions
    assert 'maxWidth: "100%"' in quick_actions
    assert "numberOfLines={2}" in quick_actions


def test_text_input_can_follow_user_text_without_flipping_screen_locale() -> None:
    chat = (ROOT / "screens/ChatScreen.tsx").read_text()
    input_component = (ROOT / "components/ui/AccessibleTextInput.tsx").read_text()

    assert 'draft ? (detectLanguage(draft) === "en" ? "ltr" : "rtl") : appDirection' in chat
    assert "textAlign={isRtlDraft ? \"right\" : \"left\"}" in chat
    assert "getLocaleDirection(i18n.language)" in input_component
    assert "writingDirection: direction" in input_component


def test_shared_cards_use_app_locale_direction() -> None:
    wardrobe_card = (ROOT / "components/wardrobe/WardrobeItemCard.tsx").read_text()
    outfit_card = (ROOT / "components/outfits/OutfitCard.tsx").read_text()
    button = (ROOT / "components/ui/AccessibleButton.tsx").read_text()

    assert "getLocaleDirection(i18n.language)" in wardrobe_card
    assert "writingDirection: direction" in wardrobe_card
    assert "getLocaleDirection(i18n.language)" in outfit_card
    assert "writingDirection: direction" in outfit_card
    assert "getLocaleDirection(i18n.language)" in button
    assert "flexDirection: ViewStyle[\"flexDirection\"]" in button
