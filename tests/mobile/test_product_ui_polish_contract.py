from pathlib import Path

ROOT = Path("mobile/src")


def test_profile_does_not_render_heels_preference_ui() -> None:
    profile = (ROOT / "screens/ProfileScreen.tsx").read_text()

    assert 'label={t("profile.heels")}' not in profile
    assert "heelsValue" not in profile
    assert "chooseHeelsPreference" not in profile
    assert 'label={t("profile.noHeels")}' not in profile
    assert 'label={t("profile.heelsOk")}' not in profile
    assert "patchConstraints({ no_heels" not in profile


def test_profile_does_not_offer_unsupported_product_languages() -> None:
    profile = (ROOT / "screens/ProfileScreen.tsx").read_text()
    assert 'label={t("profile.language")}' not in profile
    assert 'setAppLanguage("he")' not in profile
    assert "chooseLanguage" not in profile


def test_profile_uses_locale_owned_direction() -> None:
    profile = (ROOT / "screens/ProfileScreen.tsx").read_text()

    assert "isRtlLocale(i18n.language)" in profile
    assert 'flexDirection: isRtl ? "row-reverse" : "row"' in profile
    assert 'name={isRtl ? "chevron-back" : "chevron-forward"}' in profile


def test_today_first_item_cta_only_for_truly_empty_loaded_wardrobe() -> None:
    home = (ROOT / "screens/HomeScreen.tsx").read_text()

    assert "hasLoadedWardrobe = !isLoading && !error" in home
    assert "emptyWardrobe = hasLoadedWardrobe && items.length === 0" in home
    assert "hasWardrobeItems = hasLoadedWardrobe && items.length > 0" in home
    assert "items.length < 3" not in home
    assert "overview.firstGarment" in home
    assert "overview.wearToday" in home
    assert "todayContext" in home
    assert "adeleInsight" in home
    assert "buildCategorySummaries" in home
    assert "favoriteCount" in home
    assert "categorySummaries.length" in home


def test_queued_or_analyzing_items_do_not_count_as_never_added() -> None:
    home = (ROOT / "screens/HomeScreen.tsx").read_text()

    assert "items.length === 0" in home
    assert "analysis_status" not in home


def test_calendar_created_event_is_inserted_and_focus_refreshed() -> None:
    calendar = (ROOT / "screens/CalendarScreen.tsx").read_text()

    assert "useFocusEffect" in calendar
    assert "onCreated={(createdEvent)" in calendar
    assert "createdEvent" in calendar
    assert "setEvents((current)" in calendar
    assert "calendar.created" in calendar
    assert "FeedbackToast" in calendar


def test_calendar_form_localizes_visible_option_labels_without_changing_payload_values() -> None:
    form = (ROOT / "screens/CalendarEventForm.tsx").read_text()

    assert 'const OCCASIONS = ["Everyday", "Work", "Evening", "Formal", "Travel", "Weekend"]' in form
    assert "garmentLabel(option, i18n.language)" in form
    assert "setOccasion(option)" in form
    assert "setDressCode(option)" in form
    assert "writingDirection" in form


def test_main_navigation_matches_product_tabs_and_locale_direction() -> None:
    nav = (ROOT / "navigation/MainTabNavigator.tsx").read_text()
    types = (ROOT / "navigation/types.ts").read_text()
    he = (ROOT / "locales/he.json").read_text()
    en = (ROOT / "locales/en.json").read_text()

    for route in ('name="Home"', 'name="Chat"', 'name="Wardrobe"', 'name="Outfits"', 'name="Profile"'):
        assert route in nav
    assert "Outfits: undefined" in types
    assert "getLocaleDirection(i18n.language)" in nav
    assert '"looksTab": "לוקים"' in he
    assert '"looksTab": "Looks"' in en


def test_categories_are_cached_to_avoid_duplicate_fetch_loop() -> None:
    api = (ROOT / "api/index.ts").read_text()

    assert "categoriesCache" in api
    assert "categoriesInFlight" in api
    assert 'apiClient.get<CategoryListResponse>("/categories")' in api


def test_adele_avatar_renders_for_assistant_messages_only() -> None:
    chat = (ROOT / "screens/ChatScreen.tsx").read_text()

    assert 'const isUser = item.message.role === "user"' in chat
    assert "!isUser ? <AdeleAvatar size={32} /> : null" in chat
    assert "rowAlign = isUser" in chat
    assert 'flexDirection: isRtlApp ? "row-reverse" : "row"' in chat


def test_brand_logo_uses_shared_header_tokens_without_clipping() -> None:
    logo = (ROOT / "components/ui/BrandLogo.tsx").read_text()
    tokens = (ROOT / "theme/spacing.ts").read_text()

    assert "logoHeaderWidth: 206" in tokens
    assert "logoHeaderHeight: 54" in tokens
    assert "logoHeaderWidth" in logo
    assert "logoHeaderHeight" in logo
    assert "logo-wordmark.png" in logo
    assert 'size="header"' in (ROOT / "components/ui/ScreenHeader.tsx").read_text()
    assert 'overflow: "hidden"' not in logo


def test_chat_header_has_separate_brand_and_adele_identity() -> None:
    chat = (ROOT / "screens/ChatScreen.tsx").read_text()
    he = (ROOT / "locales/he.json").read_text()

    assert "<BrandLogo size=\"header\" />" in chat
    assert "<AdeleAvatar size={40} />" in chat
    assert "newChatIconButton" in chat
    assert "{t(\"chat.newChat\")}" not in chat.split("newChatIconButton")[1].split("</Pressable>")[0]
    assert '"title": "אדל"' in he


def test_clothing_detail_uses_dark_surface_and_gates_unvalidated_metadata() -> None:
    detail = (ROOT / "screens/ClothingDetailScreen.tsx").read_text()
    nav = (ROOT / "navigation/AuthenticatedNavigator.tsx").read_text()

    assert "canShowClassification" in detail
    assert '["pending_review", "scene_review", "confirmed"].includes(status)' in detail
    assert "const naturalName = garmentDisplayName(item, i18n.language)" in detail
    assert "categorySummary = canShowClassification" in detail
    assert "canShowClassification && (meta?.primary_color" in detail
    assert "backgroundColor: palette.background" in detail
    assert "backgroundColor: colors.background" in nav


def test_wardrobe_cards_do_not_show_placeholder_taxonomy_while_analyzing() -> None:
    card = (ROOT / "components/wardrobe/WardrobeItemCard.tsx").read_text()

    assert "canShowClassification" in card
    assert '["pending_review", "scene_review", "confirmed"].includes(status)' in card
    assert "displayName = canShowClassification ? naturalName" in card
    assert "detail = canShowClassification" in card
