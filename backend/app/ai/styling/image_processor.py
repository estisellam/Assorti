"""Image decode, EXIF orientation, resize, variants, and perceptual hash.

HEIC/HEIF is decoded via pillow-heif when present. Detection uses magic bytes,
never the client filename.
"""

from __future__ import annotations

import io
import logging
import time
from dataclasses import dataclass
from uuid import UUID

from app.ai.styling.image_ingest import sniff_image_format, validate_image_bytes
from app.utils.clothing_item_image_storage import (
    save_clothing_item_image,
)

logger = logging.getLogger(__name__)

MAX_ANALYSIS_EDGE = 1280
MAX_VISION_EDGE = 768
MAX_DISPLAY_EDGE = 1600
THUMB_EDGE = 400

_HEIF_READY: bool | None = None


class GarmentImageProcessor:
    """Future background-removal hook. Default is identity."""

    def process_display(self, image):  # noqa: ANN001
        return image


def heif_decoder_available() -> bool:
    global _HEIF_READY
    if _HEIF_READY is not None:
        return _HEIF_READY
    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
        _HEIF_READY = True
    except Exception:
        _HEIF_READY = False
    return _HEIF_READY


def _open_image(content: bytes):
    from PIL import Image, ImageOps

    heif_decoder_available()
    image = Image.open(io.BytesIO(content))
    image = ImageOps.exif_transpose(image)
    if image.mode not in {"RGB", "L"}:
        image = image.convert("RGB")
    elif image.mode == "L":
        image = image.convert("RGB")
    return image


def _resize(image, edge: int):
    from PIL import Image

    width, height = image.size
    longest = max(width, height)
    if longest <= edge:
        return image
    scale = edge / float(longest)
    size = (max(1, int(width * scale)), max(1, int(height * scale)))
    return image.resize(size, Image.Resampling.LANCZOS)


def _jpeg_bytes(image, *, quality: int) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality, optimize=True)
    return buffer.getvalue()


def perceptual_hash(image) -> str:
    from PIL import Image

    small = image.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    getter = getattr(small, "get_flattened_data", None)
    pixels = list(getter()) if callable(getter) else list(small.getdata())
    bits: list[str] = []
    for row in range(8):
        start = row * 9
        row_pixels = pixels[start : start + 9]
        bits.extend("1" if row_pixels[i] > row_pixels[i + 1] else "0" for i in range(8))
    return f"{int(''.join(bits), 2):016x}"


def hamming_distance(left: str, right: str) -> int:
    try:
        return bin(int(left, 16) ^ int(right, 16)).count("1")
    except ValueError:
        return 64


@dataclass(frozen=True)
class NormalizedGarmentImages:
    original: bytes
    display: bytes
    thumbnail: bytes
    vision: bytes
    content_type: str
    extension: str
    original_extension: str
    detected_format: str
    vision_ready: bool
    perceptual_hash: str | None
    heic_unsupported: bool = False


def normalize_garment_images(
    content: bytes,
    *,
    filename: str | None = None,
    content_type: str | None = None,
    timing: dict[str, object] | None = None,
) -> NormalizedGarmentImages:
    """Decode by magic bytes. Keep original bytes; emit JPEG derivatives when possible."""
    started = time.perf_counter()
    sniffed = validate_image_bytes(content)
    detected = sniff_image_format(content) or "unknown"
    if timing is not None:
        timing["original_bytes"] = len(content)
        timing["detected_format"] = detected
    logger.info(
        "[garment-image] received filename=%s content_type=%s",
        filename or "",
        content_type or "",
    )
    logger.info("[garment-image] detected_format=%s", detected.upper())
    try:
        image = _open_image(content)
        decode_ok = True
    except Exception:
        decode_ok = False
        image = None
    logger.info("[garment-image] decode_ok=%s", str(decode_ok).lower())
    if image is None:
        if timing is not None:
            timing["preprocess_ms"] = int((time.perf_counter() - started) * 1000)
        logger.info("[garment-image] vision_ready=false")
        return NormalizedGarmentImages(
            original=content,
            display=content,
            thumbnail=content,
            vision=content,
            content_type=sniffed.content_type,
            extension=sniffed.extension,
            original_extension=sniffed.extension,
            detected_format=detected,
            vision_ready=False,
            perceptual_hash=None,
            heic_unsupported=detected == "heic",
        )

    original_width, original_height = image.size
    processor = GarmentImageProcessor()
    display_image = processor.process_display(_resize(image, MAX_DISPLAY_EDGE))
    thumb = _resize(display_image, THUMB_EDGE)
    vision = _resize(display_image, MAX_VISION_EDGE)
    vision_width, vision_height = vision.size
    phash = perceptual_hash(display_image)
    vision_jpeg = _jpeg_bytes(vision, quality=80)
    if timing is not None:
        timing["original_width"] = original_width
        timing["original_height"] = original_height
        timing["vision_width"] = vision_width
        timing["vision_height"] = vision_height
        timing["vision_jpeg_bytes"] = len(vision_jpeg)
        timing["preprocess_ms"] = int((time.perf_counter() - started) * 1000)
    logger.info("[garment-image] vision_format=JPEG")
    logger.info("[garment-image] vision_ready=true")
    return NormalizedGarmentImages(
        original=content,
        display=_jpeg_bytes(display_image, quality=88),
        thumbnail=_jpeg_bytes(thumb, quality=80),
        vision=vision_jpeg,
        content_type="image/jpeg",
        extension=".jpg",
        original_extension=sniffed.extension,
        detected_format=detected,
        vision_ready=True,
        perceptual_hash=phash,
        heic_unsupported=False,
    )


def save_image_variants(user_id: UUID, stem: str, images: NormalizedGarmentImages) -> dict[str, str]:
    """Write original (true encoding) plus JPEG display/thumb when decode succeeded."""
    orig_ext = images.original_extension or ".bin"
    display_ext = images.extension if images.vision_ready else orig_ext
    mapping = {
        "original": (f"{stem}_orig{orig_ext}", images.original),
        "display": (f"{stem}{display_ext}", images.display),
        "thumbnail": (f"{stem}_t{display_ext if images.vision_ready else orig_ext}", images.thumbnail),
    }
    public: dict[str, str] = {}
    for key, (filename, payload) in mapping.items():
        public[key] = save_clothing_item_image(user_id, filename, payload)
    return public
