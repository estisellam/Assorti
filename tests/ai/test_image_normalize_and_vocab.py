from io import BytesIO

import pytest
from PIL import Image

from app.ai.styling.garment_vocab import (
    COLORS,
    FITS,
    HEEL_CATEGORIES,
    LENGTHS,
    MATERIALS,
    NECKLINES,
    PATTERNS,
    SLEEVES,
    SUBTYPES,
    display_name_he,
    label_he,
    normalize_engine_bucket,
    normalize_token,
)
from app.ai.styling.image_ingest import validate_image_bytes
from app.ai.styling.image_processor import (
    MAX_DISPLAY_EDGE,
    MAX_VISION_EDGE,
    THUMB_EDGE,
    hamming_distance,
    normalize_garment_images,
)
from app.core.exceptions import ImageTooLargeError, InvalidImageTypeError
from app.utils.clothing_item_image_storage import MAX_IMAGE_SIZE_BYTES, validate_image_upload


def _image_bytes(size: int = 32, *, mode: str = "RGB", fmt: str = "PNG", color=(12, 34, 56)) -> bytes:
    image = Image.new(mode, (size, size) if isinstance(size, int) else size, color if mode != "L" else 80)
    if mode == "RGBA":
        image = Image.new("RGBA", (size, size), (12, 34, 56, 128))
    buffer = BytesIO()
    image.save(buffer, format=fmt)
    return buffer.getvalue()


def _png(size: int = 32) -> bytes:
    return _image_bytes(size, fmt="PNG")


def test_normalize_resizes_and_hashes() -> None:
    huge = _png(2000)
    result = normalize_garment_images(huge)
    assert result.vision_ready is True
    assert result.content_type == "image/jpeg"
    assert result.perceptual_hash
    vision = Image.open(BytesIO(result.vision))
    assert max(vision.size) <= MAX_VISION_EDGE
    display = Image.open(BytesIO(result.display))
    assert display.mode == "RGB"
    assert max(display.size) <= MAX_DISPLAY_EDGE
    thumb = Image.open(BytesIO(result.thumbnail))
    assert max(thumb.size) <= THUMB_EDGE


def test_aspect_ratio_preserved() -> None:
    image = Image.new("RGB", (2000, 1000), (10, 10, 10))
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    result = normalize_garment_images(buffer.getvalue())
    vision = Image.open(BytesIO(result.vision))
    ratio = vision.size[0] / vision.size[1]
    assert abs(ratio - 2.0) < 0.05


def test_rgba_and_grayscale_become_rgb() -> None:
    rgba = normalize_garment_images(_image_bytes(40, mode="RGBA", fmt="PNG"))
    gray = normalize_garment_images(_image_bytes(40, mode="L", fmt="PNG"))
    assert Image.open(BytesIO(rgba.display)).mode == "RGB"
    assert Image.open(BytesIO(gray.display)).mode == "RGB"


def test_small_image_not_upscaled() -> None:
    result = normalize_garment_images(_png(64))
    vision = Image.open(BytesIO(result.vision))
    assert vision.size == (64, 64)


def test_jpeg_exif_not_copied_into_derivatives() -> None:
    image = Image.new("RGB", (80, 40), (1, 2, 3))
    buffer = BytesIO()
    exif = image.getexif()
    exif[0x010F] = "AssortiCam"
    image.save(buffer, format="JPEG", exif=exif)
    result = normalize_garment_images(buffer.getvalue())
    derived = Image.open(BytesIO(result.display))
    assert not derived.getexif() or 0x010F not in derived.getexif()


def test_reject_empty_and_corrupt() -> None:
    with pytest.raises(InvalidImageTypeError):
        validate_image_bytes(b"")
    with pytest.raises(InvalidImageTypeError):
        validate_image_bytes(b"not-an-image")


def test_oversized_upload_rejected() -> None:
    with pytest.raises(ImageTooLargeError):
        validate_image_upload("item.jpg", "image/jpeg", MAX_IMAGE_SIZE_BYTES + 1)


def test_wrong_extension_rejected() -> None:
    with pytest.raises(InvalidImageTypeError):
        validate_image_upload("item.gif", "image/gif", 100)


def test_heic_without_decoder_is_not_vision_ready() -> None:
    fake = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 20
    sniffed = validate_image_bytes(fake)
    assert sniffed.vision_ready is False
    result = normalize_garment_images(fake)
    assert result.heic_unsupported is True
    assert result.vision_ready is False


def test_similar_images_have_small_hamming() -> None:
    left = normalize_garment_images(_png(64)).perceptual_hash
    right = normalize_garment_images(_png(64)).perceptual_hash
    assert left and right
    assert hamming_distance(left, right) <= 2


def test_different_images_are_not_duplicates() -> None:
    left_img = Image.new("RGB", (64, 64), (0, 0, 0))
    right_img = Image.new("RGB", (64, 64), (0, 0, 0))
    for x in range(64):
        for y in range(64):
            if (x // 8 + y // 8) % 2:
                left_img.putpixel((x, y), (255, 255, 255))
            if x < 32:
                right_img.putpixel((x, y), (255, 255, 255))
    left_buf, right_buf = BytesIO(), BytesIO()
    left_img.save(left_buf, format="PNG")
    right_img.save(right_buf, format="PNG")
    left = normalize_garment_images(left_buf.getvalue()).perceptual_hash
    right = normalize_garment_images(right_buf.getvalue()).perceptual_hash
    assert hamming_distance(left, right) > 8


def test_vocab_unknown_stays_none() -> None:
    assert normalize_engine_bucket("probably a chic shirt") is None
    assert normalize_token("chartreuse", COLORS) is None
    assert normalize_token("SILK", MATERIALS) == "silk"
    assert normalize_token(None, FITS) is None
    assert normalize_token("???", PATTERNS) is None
    assert normalize_token("crew", NECKLINES) == "crew"
    assert normalize_token("stiletto", HEEL_CATEGORIES) == "stiletto"
    assert normalize_token("tote", SUBTYPES["bag"]) == "tote"
    assert normalize_token("short", SLEEVES) == "short"
    assert normalize_token("midi", LENGTHS) == "midi"


def test_display_name_he_is_deterministic() -> None:
    assert "סליפ" in display_name_he(
        engine_bucket="dress",
        subtype="slip_dress",
        color="black",
        material="satin",
        length="midi",
    )
    jeans = display_name_he(engine_bucket="bottom", subtype="jeans", color="blue", material="denim", length=None)
    assert "ג'ינס" in jeans
    sneakers = display_name_he(engine_bucket="shoe", subtype="sneaker", color="white", material=None, length=None)
    assert "סניקרס" in sneakers
    blazer = display_name_he(engine_bucket="outer", subtype="blazer", color="beige", material=None, length=None)
    assert "בלייזר" in blazer
    bag = display_name_he(engine_bucket="bag", subtype="shoulder", color="black", material=None, length=None)
    assert "null" not in bag.lower()
    assert "unknown" not in bag.lower()
    sparse = display_name_he(engine_bucket=None, subtype=None, color=None, material=None, length=None)
    assert sparse == "פריט חדש"
    assert label_he("black") == "שחור"



def _png(size: int = 32) -> bytes:
    image = Image.new("RGB", (size, size), (12, 34, 56))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_normalize_resizes_and_hashes() -> None:
    huge = _png(2000)
    result = normalize_garment_images(huge)
    assert result.vision_ready is True
    assert result.content_type == "image/jpeg"
    assert result.perceptual_hash
    vision = Image.open(BytesIO(result.vision))
    assert max(vision.size) <= MAX_VISION_EDGE
    display = Image.open(BytesIO(result.display))
    assert display.mode == "RGB"


def test_similar_images_have_small_hamming() -> None:
    left = normalize_garment_images(_png(64)).perceptual_hash
    right = normalize_garment_images(_png(64)).perceptual_hash
    assert left and right
    assert hamming_distance(left, right) <= 2


def test_vocab_unknown_stays_none() -> None:
    assert normalize_engine_bucket("probably a chic shirt") is None
    assert normalize_token("chartreuse", COLORS) is None


def test_display_name_he_is_deterministic() -> None:
    assert "סליפ" in display_name_he(
        engine_bucket="dress",
        subtype="slip_dress",
        color="black",
        material="satin",
        length="midi",
    )
    assert label_he("black") == "שחור"


def test_color_and_pattern_aliases() -> None:
    assert normalize_token("navy blue", COLORS) == "navy"
    assert normalize_token("dark blue", COLORS) == "navy"
    assert normalize_token("off-white", COLORS) == "ivory"
    assert normalize_token("charcoal", COLORS) == "gray"
    assert normalize_token("light wash blue", COLORS) == "blue"
    assert normalize_token("cream", COLORS) == "cream"
    assert normalize_token("leopard", PATTERNS) == "animal"
    assert normalize_token("zebra", PATTERNS) == "animal"
    assert normalize_token("mint", COLORS) == "green"
    assert normalize_token("slingback", SUBTYPES["shoe"]) == "slingback"
    assert normalize_token("crochet", MATERIALS) == "crochet"
    from app.ai.styling.garment_vocab import infer_engine_bucket

    assert infer_engine_bucket(subtype="mule") == "shoe"
    assert infer_engine_bucket(explicit="top", subtype="cardigan") == "outer"
