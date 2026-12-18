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

from app.ai.styling.background_removal import cut_out
from app.ai.styling.image_ingest import sniff_image_format, validate_image_bytes
from app.config.settings import settings
from app.utils.clothing_item_image_storage import (
    save_clothing_item_image,
)

logger = logging.getLogger(__name__)

MAX_ANALYSIS_EDGE = 1280
MAX_VISION_EDGE = 512
MAX_DISPLAY_EDGE = 1600
THUMB_EDGE = 400

_HEIF_READY: bool | None = None
_TILE_RATIO = 3 / 4


class GarmentImageProcessor:
    """Replace the display photo with a local rembg cut-out when that step is enabled."""

    def process_display(self, image):  # noqa: ANN001
        outcome = cut_out(image, enabled=True)
        if outcome.image is not None:
            return outcome.image
        if outcome.reason == "poor_mask":
            return _center_crop_tile(image)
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
    from PIL import ImageOps

    from app.utils.image_guard import open_upload_image

    heif_decoder_available()
    image = open_upload_image(content)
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


def _png_bytes(image) -> bytes:  # noqa: ANN001
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _center_crop_tile(image):  # noqa: ANN001
    """Centre-crop to the wardrobe frame ratio when a cut-out cannot be trusted."""
    width, height = image.size
    if width < 2 or height < 2:
        return image
    current = width / height
    if abs(current - _TILE_RATIO) < 0.02:
        return image
    if current > _TILE_RATIO:
        new_width = max(1, int(round(height * _TILE_RATIO)))
        left = max(0, (width - new_width) // 2)
        return image.crop((left, 0, left + new_width, height))
    new_height = max(1, int(round(width / _TILE_RATIO)))
    top = max(0, (height - new_height) // 2)
    return image.crop((0, top, width, top + new_height))


def _composite_on_white(image):  # noqa: ANN001
    from PIL import Image

    background = Image.new("RGB", image.size, (255, 255, 255))
    background.paste(image, mask=image.getchannel("A"))
    return background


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
    remove_background: bool | None = None,
) -> NormalizedGarmentImages:
    """Decode by magic bytes. Keep the original. Store a transparent PNG when the background is removed."""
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
    display_rgb = _resize(image, MAX_DISPLAY_EDGE)
    if remove_background is None:
        remove = settings.remove_background
    else:
        remove = remove_background
    removal_started = time.perf_counter()
    if remove:
        display_image = GarmentImageProcessor().process_display(display_rgb)
    else:
        display_image = display_rgb
        logger.info("[garment-image] background_removal=disabled")
    transparent = getattr(display_image, "mode", "") == "RGBA"
    if transparent:
        display_bytes = _png_bytes(display_image)
        thumb_bytes = _png_bytes(_resize(display_image, THUMB_EDGE))
        stored_type = "image/png"
        stored_ext = ".png"
        hash_image = _composite_on_white(display_image)
    else:
        display_bytes = _jpeg_bytes(display_image, quality=88)
        thumb_bytes = _jpeg_bytes(_resize(display_image, THUMB_EDGE), quality=80)
        stored_type = "image/jpeg"
        stored_ext = ".jpg"
        hash_image = display_image
    vision = _resize(display_rgb, MAX_VISION_EDGE)
    vision_width, vision_height = vision.size
    phash = perceptual_hash(hash_image)
    vision_jpeg = _jpeg_bytes(vision, quality=80)
    if timing is not None:
        timing["original_width"] = original_width
        timing["original_height"] = original_height
        timing["vision_width"] = vision_width
        timing["vision_height"] = vision_height
        timing["vision_jpeg_bytes"] = len(vision_jpeg)
        timing["background_removal_ms"] = int((time.perf_counter() - removal_started) * 1000)
        timing["background_removed"] = transparent
        timing["preprocess_ms"] = int((time.perf_counter() - started) * 1000)
    logger.info("[garment-image] display_format=%s", "PNG" if transparent else "JPEG")
    logger.info("[garment-image] vision_format=JPEG")
    logger.info("[garment-image] vision_ready=true")
    return NormalizedGarmentImages(
        original=content,
        display=display_bytes,
        thumbnail=thumb_bytes,
        vision=vision_jpeg,
        content_type=stored_type,
        extension=stored_ext,
        original_extension=sniffed.extension,
        detected_format=detected,
        vision_ready=True,
        perceptual_hash=phash,
        heic_unsupported=False,
    )


def save_image_variants(user_id: UUID, stem: str, images: NormalizedGarmentImages) -> dict[str, str]:
    """Write the original plus a PNG cut-out, or JPEG derivatives when removal is skipped."""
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
