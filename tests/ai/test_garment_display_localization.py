"""Localized garment display names and taxonomy leak repair."""

from uuid import uuid4

from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import (
    UserPreferencesContext,
    WardrobeContext,
    WardrobeItemContext,
    WardrobeSummary,
)
from app.ai.services.adelle_service import AdelleService
from app.ai.garment_display import (
    has_hebrew_taxonomy_leak,
    localize_garment_display_name,
    replace_hebrew_taxonomy_leaks,
)


class _Item:
    def __init__(self, name: str, color: str | None = None, category: str = "Bottoms") -> None:
        self.name = name
        self.color = color
        self.category = category


def test_hebrew_display_name_uses_metadata_instead_of_english_item_name() -> None:
    metadata = GarmentFashionMetadata(
        engine_bucket="bottom",
        subcategory="skirt",
        primary_color="red",
    )
    item = _Item("red skirt", color="red")
    assert (
        localize_garment_display_name(item=item, metadata=metadata, locale="he")
        == "חצאית אדומה"
    )


def test_hebrew_taxonomy_leak_is_repaired_from_known_metadata() -> None:
    item = WardrobeItemContext(
        id=uuid4(),
        name="חצאית אדומה",
        category="Bottoms",
        color="red",
        fashion_metadata=GarmentFashionMetadata(
            engine_bucket="bottom",
            subcategory="skirt",
            primary_color="red",
        ),
    )
    repaired, changed = replace_hebrew_taxonomy_leaks(
        "שילוב אלגנטי עם סוודר סריג זית וred skirt.",
        items=[item],
        locale="he",
    )
    assert changed is True
    assert "red skirt" not in repaired
    assert "חצאית אדומה" in repaired
    assert has_hebrew_taxonomy_leak(repaired) is False


def test_adelle_response_guard_falls_back_when_hebrew_leak_cannot_be_repaired() -> None:
    context = WardrobeContext(
        intent=AdelleIntent.OUTFIT_RECOMMENDATION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=1),
    )
    repaired = AdelleService._repair_locale_taxonomy_leaks(
        "בחרתי עבורך לוק עם pink pants.",
        wardrobe_context=context,
        locale="he",
        has_outfit_ids=True,
    )
    assert repaired == "הרכבתי לך לוק מהארון שלך עם הפריטים שמופיעים כאן."
