from pathlib import Path
from uuid import uuid4

from app.ai.garment_analysis.analyzer import GarmentAnalyzer, load_item_image_bytes
from app.ai.recommendation.engine_buckets import engine_bucket
from app.ai.recommendation.footwear import is_heeled_footwear
from app.ai.recommendation.user_outfit_constraints import (
    UserOutfitConstraints,
    candidate_satisfies_constraints,
)
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.styling.image_ingest import sniff_image_format, strip_jpeg_exif, validate_image_bytes
from app.core.exceptions import InvalidImageTypeError
import pytest


PNG_1x1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\x00\x00\x00\x04\x00\x01"
    b"\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_sniff_png() -> None:
    assert sniff_image_format(PNG_1x1) == "png"
    result = validate_image_bytes(PNG_1x1)
    assert result.vision_ready is True
    assert result.extension == ".png"


def test_reject_non_image() -> None:
    with pytest.raises(InvalidImageTypeError):
        validate_image_bytes(b"not-an-image")


def test_strip_jpeg_exif_noop_on_png() -> None:
    assert strip_jpeg_exif(PNG_1x1) == PNG_1x1


def test_load_item_image_bytes_resolves_uploads_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "item.png"
    path.write_bytes(PNG_1x1)
    monkeypatch.setattr(
        "app.utils.clothing_item_image_storage.resolve_local_image_path",
        lambda _public: path,
    )
    loaded = load_item_image_bytes("/uploads/clothing-items/user/item.png")
    assert loaded == PNG_1x1


def test_load_item_image_bytes_does_not_treat_url_as_cwd_path() -> None:
    assert load_item_image_bytes("/uploads/missing/not-real.png") is None


def test_engine_bucket_prefers_metadata() -> None:
    meta = GarmentFashionMetadata(engine_bucket="shoe", category="Accessories")
    assert engine_bucket("Accessories", "Evening", metadata=meta) == "shoe"


def test_engine_bucket_legacy_fallback() -> None:
    assert engine_bucket("Tops", "White Blouse") == "top"


def test_no_heels_uses_metadata_not_name() -> None:
    item = WardrobeItemContext(
        id=uuid4(),
        name="Evening Shoe",
        category="Shoes",
        color="black",
        fashion_metadata=GarmentFashionMetadata(
            engine_bucket="shoe",
            heel_category="stiletto",
            shoe_type="heel",
        ),
    )
    constraints = UserOutfitConstraints(no_heels=True)
    assert (
        candidate_satisfies_constraints(
            (item.id,),
            constraints=constraints,
            items_by_id={item.id: item},
        )
        is False
    )


def test_no_heels_legacy_name() -> None:
    item = WardrobeItemContext(
        id=uuid4(),
        name="Black Pumps",
        category="Shoes",
        color="black",
    )
    constraints = UserOutfitConstraints(no_heels=True)
    assert (
        candidate_satisfies_constraints(
            (item.id,),
            constraints=constraints,
            items_by_id={item.id: item},
        )
        is False
    )


def test_vision_disabled_without_model() -> None:
    analyzer = GarmentAnalyzer(llm_gateway=object(), vision_model="")
    assert analyzer._supports_vision() is False
