"""Wardrobe color advisor tests."""

from __future__ import annotations

from uuid import uuid4

from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import ColorCount, WardrobeContext, WardrobeItemContext, WardrobeSummary, UserPreferencesContext
from app.ai.services.wardrobe_color_advisor import WardrobeColorAdvisor
from app.ai.wardrobe_index.schemas import IndexedGarment, WardrobeIndex


def _context(*colors: tuple[str, int]) -> WardrobeContext:
    return WardrobeContext(
        intent=AdelleIntent.STYLE_QUESTION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(total_items=sum(count for _, count in colors)),
        color_distribution=[
            ColorCount(color=color, count=count) for color, count in colors
        ],
        wardrobe_items=[],
    )


def _item(name: str, category: str, color: str) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=uuid4(),
        name=name,
        category=category,
        color=color,
        tags=[],
    )


def _index(*items: WardrobeItemContext) -> WardrobeIndex:
    garments = tuple(
        IndexedGarment(item=item, bucket=engine_bucket(item.category, item.name))
        for item in items
    )
    return WardrobeIndex(
        user_id=uuid4(),
        version_token="v1",
        garments=garments,
        total_items=len(garments),
    )


def test_color_advisor_analyzes_existing_palette_without_questions() -> None:
    report = WardrobeColorAdvisor().build_report(
        _context(("black", 8), ("white", 6), ("beige", 4), ("navy", 3))
    )
    assert report.dominant_colors
    assert report.balance_label == "mostly neutral"
    assert "Dominant colors" in report.narrative
    assert "What colors do you already have" not in report.narrative.lower()


def test_color_advisor_uses_wardrobe_index_distribution() -> None:
    wardrobe_index = _index(
        _item("Red Top", "Tops", "red"),
        _item("Rust Skirt", "Skirts", "rust"),
        _item("Orange Blouse", "Tops", "orange"),
        _item("Terracotta Pants", "Trousers", "terracotta"),
    )
    report = WardrobeColorAdvisor().build_report(
        _context(("black", 5), ("grey", 4)),
        wardrobe_index=wardrobe_index,
    )
    assert report.balance_label in {"warm", "colorful"}
    assert report.color_distribution["red"] == 1
    assert report.missing_colors != ("sage green", "burgundy", "camel")
    assert "Wardrobe color insights" in report.narrative


def test_different_wardrobes_receive_different_recommendations() -> None:
    neutral_report = WardrobeColorAdvisor().build_report(
        _context(("black", 8), ("grey", 6), ("white", 4))
    )
    warm_report = WardrobeColorAdvisor().build_report(
        _context(),
        wardrobe_index=_index(
            _item("Red Top", "Tops", "red"),
            _item("Rust Skirt", "Skirts", "rust"),
            _item("Orange Blouse", "Tops", "orange"),
            _item("Terracotta Pants", "Trousers", "terracotta"),
        ),
    )
    cool_report = WardrobeColorAdvisor().build_report(
        _context(),
        wardrobe_index=_index(
            _item("Blue Top", "Tops", "blue"),
            _item("Teal Skirt", "Skirts", "teal"),
            _item("Navy Pants", "Trousers", "navy"),
            _item("Emerald Dress", "Dresses", "emerald"),
        ),
    )

    assert neutral_report.missing_colors != warm_report.missing_colors
    assert warm_report.missing_colors != cool_report.missing_colors
    assert warm_report.missing_colors == ("cream", "ivory", "powder pink", "black") or warm_report.missing_colors[0] in {
        "cream",
        "ivory",
        "cobalt",
        "sage green",
    }
    assert "camel" in cool_report.missing_colors or "rust" in cool_report.missing_colors


def test_navy_dominant_wardrobe_recommends_warm_accents_not_static_triplet() -> None:
    report = WardrobeColorAdvisor().build_report(
        _context(),
        wardrobe_index=_index(
            _item("Navy Blazer", "Blazers", "navy"),
            _item("Navy Tee", "Tops", "navy"),
            _item("Navy Trousers", "Trousers", "navy"),
            _item("White Shirt", "Tops", "white"),
        ),
    )
    assert report.missing_colors[:2] == ("camel", "rust") or "camel" in report.missing_colors[:2]
    assert report.missing_colors[:3] != ("sage green", "burgundy", "camel")
    assert report.color_recommendations
    assert "navy" in report.color_recommendations[0].reason.lower()


def test_color_explanations_vary_by_wardrobe_analysis() -> None:
    neutral_report = WardrobeColorAdvisor().build_report(
        _context(("black", 8), ("grey", 6), ("white", 4))
    )
    cool_report = WardrobeColorAdvisor().build_report(
        _context(),
        wardrobe_index=_index(
            _item("Blue Top", "Tops", "blue"),
            _item("Teal Skirt", "Skirts", "teal"),
            _item("Navy Pants", "Trousers", "navy"),
            _item("Emerald Dress", "Dresses", "emerald"),
        ),
    )

    neutral_reasons = {entry.reason for entry in neutral_report.color_recommendations}
    cool_reasons = {entry.reason for entry in cool_report.color_recommendations}
    assert neutral_reasons != cool_reasons
    assert not any("complement your wardrobe beautifully" in reason for reason in neutral_reasons)
    assert not any(
        "broaden your palette without disrupting your foundation" in entry.description
        for entry in WardrobeColorAdvisor().build_gap_entries(neutral_report)
    )
    assert "black" in next(iter(neutral_reasons)).lower() or "neutral" in next(iter(neutral_reasons)).lower()
    assert any("cool" in reason.lower() or "warm" in reason.lower() for reason in cool_reasons)
