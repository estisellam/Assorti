"""Outfit metadata builder tests."""

from __future__ import annotations

from uuid import uuid4

from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.services.outfit_metadata_builder import (
    build_generated_outfit_metadata,
    build_outfit_name,
)


def _item(*, name: str, category: str, color: str) -> WardrobeItemContext:
    item_id = uuid4()
    return WardrobeItemContext(
        id=item_id,
        name=name,
        category=category,
        color=color,
        image_path=None,
    )


def test_build_outfit_name_is_deterministic_for_same_items() -> None:
    first = uuid4()
    second = uuid4()
    item_ids = (first, second)
    name_a = build_outfit_name(
        item_ids=item_ids,
        occasion="evening",
        palette_key="neutral",
        style_key="elegant",
        silhouette="tailored",
    )
    name_b = build_outfit_name(
        item_ids=item_ids,
        occasion="evening",
        palette_key="neutral",
        style_key="elegant",
        silhouette="tailored",
    )
    assert name_a == name_b
    assert name_a


def test_build_generated_outfit_metadata_includes_palette_and_style_family() -> None:
    top = _item(name="Silk Blouse", category="Tops", color="Ivory")
    bottom = _item(name="Tailored Trousers", category="Bottoms", color="Black")
    item_ids = (top.id, bottom.id)
    metadata = build_generated_outfit_metadata(
        item_ids=item_ids,
        items_by_id={top.id: top, bottom.id: bottom},
        occasion="office",
        style="elegant",
        season="Fall",
        reasoning_summary="Clean lines with quiet contrast.",
        wardrobe_decision_notes=[
            "I avoided another black blazer because you already have several pieces serving that role."
        ],
        refinement_kind=None,
    )
    assert metadata["name"]
    assert metadata["dominant_palette"]
    assert metadata["style_family"]
    assert "black blazer" in str(metadata["stylist_notes"]).lower()


def test_build_generated_outfit_metadata_bundle_uses_wardrobe_decision_notes() -> None:
    from app.ai.services.adelle_service import AdelleService

    top = _item(name="White Shirt", category="Tops", color="White")
    bottom = _item(name="Black Trousers", category="Bottoms", color="Black")
    extra_blazer = _item(name="Black Blazer", category="Outerwear", color="Black")
    item_ids = (top.id, bottom.id)
    metadata = AdelleService._build_generated_outfit_metadata_bundle(
        item_ids=item_ids,
        items_by_id={top.id: top, bottom.id: bottom},
        wardrobe_items=[top, bottom, extra_blazer],
        occasion="office",
        style="classic",
        season="Fall",
        reasoning_summary="The white shirt anchors the look with crisp contrast.",
    )
    assert metadata["name"]
    assert "white shirt" in str(metadata["stylist_notes"]).lower()


def test_build_generated_outfit_metadata_bundle_accepts_locale() -> None:
    from app.ai.services.adelle_service import AdelleService

    top = _item(name="White Shirt", category="Tops", color="White")
    bottom = _item(name="Black Trousers", category="Bottoms", color="Black")
    metadata = AdelleService._build_generated_outfit_metadata_bundle(
        item_ids=(top.id, bottom.id),
        items_by_id={top.id: top, bottom.id: bottom},
        wardrobe_items=[top, bottom],
        occasion="office",
        style="classic",
        season="Fall",
        locale="he",
    )
    assert metadata["name"]
