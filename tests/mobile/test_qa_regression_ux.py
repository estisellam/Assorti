from pathlib import Path

ROOT = Path("mobile/src")


def test_success_toast_auto_dismisses() -> None:
    toast = (ROOT / "components/ui/FeedbackToast.tsx").read_text()
    assert "SUCCESS_TOAST_MS = 1800" in toast
    assert "setTimeout(onDismiss, timeout)" in toast
    wardrobe = (ROOT / "screens/WardrobeScreen.tsx").read_text()
    assert "FeedbackToast" in wardrobe
    assert "styles.toast" not in wardrobe


def test_add_item_wording_he_and_en() -> None:
    he = (ROOT / "locales/he.json").read_text()
    en = (ROOT / "locales/en.json").read_text()
    assert '"addItem": "הוספת פריט"' in he
    assert '"addItem": "Add item"' in en


def test_header_logo_uses_shared_brand_token() -> None:
    header = (ROOT / "components/ui/ScreenHeader.tsx").read_text()
    logo = (ROOT / "components/ui/BrandLogo.tsx").read_text()
    tokens = (ROOT / "theme/spacing.ts").read_text()
    assert 'size="header"' in header
    assert "logoHeaderWidth" in tokens
    assert "logoHeaderWidth: 206" in tokens
    assert "logoHeaderWidth" in logo
    assert "width: 80" not in header


def test_analysis_loading_and_no_duplicate_continue() -> None:
    modal = (ROOT / "components/wardrobe/AddItemModal.tsx").read_text()
    assert "wardrobe.analyzing" in modal
    assert 'phase === "preview"' in modal
    form = (ROOT / "api/clothingImageForm.ts").read_text()
    assert "resize: { width: 1280 }" in form


def test_wardrobe_list_requests_are_deduped_and_invalidated() -> None:
    api = (ROOT / "api/index.ts").read_text()
    assert "wardrobeItemsInFlight" in api
    assert "WARDROBE_CACHE_TTL_MS" in api
    assert "clearWardrobeItemsCache()" in api
    assert "wardrobeCacheGeneration" in api
    assert "generation === wardrobeCacheGeneration" in api
    assert "wardrobeItemsInFlight.get(key)" in api
    for mutation in ("createItem", "updateItem", "confirmFashionMetadata", "reanalyze", "uploadItemImage", "deleteItem"):
        assert mutation in api
    auth = (ROOT / "auth/AuthContext.tsx").read_text()
    assert "clearWardrobeItemsCache" in auth
    assert "authService.logout" in auth
