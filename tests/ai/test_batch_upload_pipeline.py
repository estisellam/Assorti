"""Synthetic-image tests for batch detection, cleaning, and the fallback path."""

from io import BytesIO

from PIL import Image, ImageOps

from app.ai.batch_upload.pipeline import BatchPipeline
from app.ai.batch_upload.stages import (
    FlatBackgroundSegmenter,
    MaskBackgroundRemover,
    prepare_boxes,
    strip_metadata,
)
from app.ai.batch_upload.types import Box, Detection


class ScriptedDetector:
    def __init__(self, detection: Detection | None = None, error: Exception | None = None) -> None:
        self._detection = detection or Detection(items=[])
        self._error = error

    def detect(self, image: Image.Image) -> Detection:
        if self._error:
            raise self._error
        return self._detection


def _png_with_garment() -> bytes:
    image = Image.new("RGB", (80, 80), "white")
    for x in range(10, 40):
        for y in range(10, 40):
            image.putpixel((x, y), (180, 30, 30))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _pipeline(detector: ScriptedDetector) -> BatchPipeline:
    return BatchPipeline(
        detector,
        FlatBackgroundSegmenter(),
        MaskBackgroundRemover(),
        tagger=type("Tagger", (), {"tag": lambda self, image_bytes: {"display_name": "Red top", "primary_color": "red"}})(),
    )


def test_pipeline_crops_removes_background_and_tags() -> None:
    box = Box(x=0.1, y=0.1, width=0.4, height=0.4, label="shirt")
    result = _pipeline(ScriptedDetector(Detection(items=[box]))).run(_png_with_garment())

    assert result.failure is None
    assert len(result.items) == 1
    assert result.items[0].tags["display_name"] == "Red top"
    cleaned = Image.open(BytesIO(result.items[0].cleaned_png))
    assert cleaned.mode == "RGBA"
    assert cleaned.getpixel((0, 0))[3] == 0
    assert cleaned.getpixel((20, 20))[3] == 255


def test_no_items_falls_back() -> None:
    result = _pipeline(ScriptedDetector(Detection(items=[]))).run(_png_with_garment())

    assert result.failure == "none_detected"
    assert result.items == []
    assert "one piece" in (result.message or "")


def test_person_in_photo_falls_back() -> None:
    result = _pipeline(ScriptedDetector(Detection(items=[], contains_person=True))).run(_png_with_garment())

    assert result.failure == "person_in_photo"
    assert "laid flat" in (result.message or "")


def test_detection_error_falls_back() -> None:
    result = _pipeline(ScriptedDetector(error=RuntimeError("offline"))).run(_png_with_garment())

    assert result.failure == "detection_failed"


def test_a_pair_of_shoes_is_one_item() -> None:
    left = Box(x=0.1, y=0.4, width=0.2, height=0.25, label="shoe")
    right = Box(x=0.28, y=0.42, width=0.2, height=0.25, label="shoe")

    merged = prepare_boxes([left, right])

    assert len(merged) == 1
    assert merged[0].label == "shoes"


def test_strip_metadata_drops_exif() -> None:
    image = Image.new("RGB", (8, 8), "white")
    exif = image.getexif()
    exif[0x010F] = "SecretCam"
    buffer = BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    stripped = strip_metadata(buffer.getvalue())

    assert stripped.startswith(b"\x89PNG")
    assert b"SecretCam" not in stripped
    assert not ImageOps.exif_transpose(Image.open(BytesIO(stripped))).getexif()
