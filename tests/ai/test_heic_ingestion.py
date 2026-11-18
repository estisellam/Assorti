from io import BytesIO

import pytest
from PIL import Image

from app.ai.styling.image_ingest import sniff_image_format, validate_image_bytes
from app.ai.styling.image_processor import (
    heif_decoder_available,
    normalize_garment_images,
)


JPEG_MAGIC = b"\xff\xd8\xff"


def _png_bytes() -> bytes:
    image = Image.new("RGB", (32, 32), (12, 34, 56))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _jpeg_bytes() -> bytes:
    image = Image.new("RGB", (48, 32), (200, 10, 10))
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue()


def _heif_bytes() -> bytes:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    image = Image.new("RGB", (32, 24), (180, 20, 20))
    buffer = BytesIO()
    image.save(buffer, format="HEIF")
    return buffer.getvalue()


def test_jpeg_bytes_are_vision_ready() -> None:
    result = normalize_garment_images(_jpeg_bytes(), filename="x.jpg", content_type="image/jpeg")
    assert result.detected_format == "jpeg"
    assert result.vision_ready is True
    assert result.vision.startswith(JPEG_MAGIC)


def test_heic_content_named_jpg_is_detected_from_bytes() -> None:
    if not heif_decoder_available():
        pytest.skip("pillow-heif missing")
    try:
        payload = _heif_bytes()
    except Exception:
        pytest.skip("heif encode unavailable")
    assert sniff_image_format(payload) == "heic"
    sniffed = validate_image_bytes(payload)
    assert sniffed.content_type == "image/heic"
    result = normalize_garment_images(payload, filename="test.jpg", content_type="image/jpeg")
    assert result.detected_format == "heic"
    assert result.vision_ready is True
    assert result.vision.startswith(JPEG_MAGIC)
    assert sniff_image_format(result.original) == "heic"


def test_heic_named_heic_is_vision_ready() -> None:
    if not heif_decoder_available():
        pytest.skip("pillow-heif missing")
    try:
        payload = _heif_bytes()
    except Exception:
        pytest.skip("heif encode unavailable")
    result = normalize_garment_images(payload, filename="photo.heic")
    assert result.vision_ready is True
    assert result.vision.startswith(JPEG_MAGIC)


def test_corrupt_image_is_not_legacy_vision() -> None:
    fake = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 20
    result = normalize_garment_images(fake, filename="broken.jpg")
    assert result.detected_format == "heic"
    assert result.vision_ready is False
    assert result.heic_unsupported is True


def test_png_to_vision_jpeg() -> None:
    result = normalize_garment_images(_png_bytes(), filename="a.png")
    assert result.vision_ready is True
    assert result.vision.startswith(JPEG_MAGIC)


def test_vision_provider_receives_jpeg_from_heif() -> None:
    if not heif_decoder_available():
        pytest.skip("pillow-heif missing")
    try:
        payload = _heif_bytes()
    except Exception:
        pytest.skip("heif encode unavailable")
    result = normalize_garment_images(payload, filename="test.jpg")
    captured: list[bytes] = []

    class _Capture:
        name = "capture"

        def extract(self, image_bytes: bytes):  # noqa: ANN001
            captured.append(image_bytes)
            from app.ai.providers.vision import VisualExtraction

            return VisualExtraction(
                payload={"engine_bucket": "shoe", "subtype": "sneaker", "color": "red"},
                model="mock",
                provider="test",
            )

    from types import SimpleNamespace
    from uuid import uuid4

    from app.ai.garment_analysis.analyzer import GarmentAnalyzer

    analyzer = GarmentAnalyzer(vision_provider=_Capture(), vision_model="mock")
    item = SimpleNamespace(id=uuid4(), tags=[], season=None, occasion=None, color=None, category=None)
    analyzer.analyze_item(item, image_bytes=result.vision)
    assert captured and captured[0].startswith(JPEG_MAGIC)
