"""Adèle judges what fits the current request, instead of trusting a single label."""

from uuid import UUID

from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.styling.current_suitability import refine_classification


def _item(
    name: str,
    *,
    category: str = "Top",
    metadata: GarmentFashionMetadata | None = None,
) -> WardrobeItemContext:
    return WardrobeItemContext(
        id=UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"),
        name=name,
        category=category,
        color="navy",
        fashion_metadata=metadata,
    )


def test_a_work_blazer_can_be_right_for_dinner() -> None:
    blazer = _item(
        "Navy Blazer",
        category="Blazer",
        metadata=GarmentFashionMetadata(
            subcategory="blazer",
            material="wool",
            formality_score=7,
            occasions=["work"],
        ),
    )
    hoodie = _item(
        "Grey Hoodie",
        category="Hoodie",
        metadata=GarmentFashionMetadata(
            subcategory="hoodie",
            formality_score=2,
            occasions=["casual"],
        ),
    )
    dinner = OutfitScoringContext(occasion="dinner")
    assert score_item(blazer, dinner) > score_item(hoodie, dinner)


def test_weight_overrides_a_wrong_season_label() -> None:
    linen = _item(
        "Linen Shirt",
        metadata=GarmentFashionMetadata(material="linen", suitable_seasons=["winter"]),
    )
    coat = _item(
        "Wool Coat",
        category="Coat",
        metadata=GarmentFashionMetadata(
            subcategory="coat",
            material="wool",
            suitable_seasons=["summer"],
        ),
    )
    summer = OutfitScoringContext(season="summer")
    assert score_item(linen, summer) > score_item(coat, summer)


def test_all_season_still_matches_a_specific_season() -> None:
    shirt = GarmentFashionMetadata(suitable_seasons=["all_season"])
    assert shirt.matches_season("winter") is True
    assert shirt.matches_season("autumn") is True


def test_missing_classification_is_filled_from_the_cut_and_not_overwritten() -> None:
    filled = refine_classification(
        GarmentFashionMetadata(material="denim", subcategory="midi_skirt", engine_bucket="bottom")
    )
    assert filled.formality_score == 5
    assert filled.suitable_seasons == ["all_season"]
    assert "casual" in filled.occasions
    assert "work" in filled.occasions

    kept = refine_classification(
        GarmentFashionMetadata(
            material="denim",
            formality_score=2,
            suitable_seasons=["winter"],
            occasions=["formal"],
        )
    )
    assert kept.formality_score == 2
    assert kept.suitable_seasons == ["winter"]
    assert kept.occasions == ["formal"]
