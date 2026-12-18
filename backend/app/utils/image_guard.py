"""Safe image opening for untrusted uploads.

Only the formats the product accepts are decoded, and the pixel count is
checked from the header before any pixel data is allocated.
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image

from app.core.exceptions import InvalidImageTypeError

ALLOWED_IMAGE_FORMATS = ["JPEG", "PNG", "WEBP", "HEIF"]
MAX_IMAGE_PIXELS = 20_000_000


def _allowed_formats() -> list[str]:
    """Allowed formats whose decoder is available (HEIF needs pillow-heif)."""
    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
    except Exception:  # pillow-heif is optional
        pass
    Image.init()
    return [name for name in ALLOWED_IMAGE_FORMATS if name in Image.OPEN]


def open_upload_image(content: bytes) -> Image.Image:
    """Open image bytes lazily, rejecting other formats and oversized dimensions.

    Raises InvalidImageTypeError. The returned image has not decoded pixels yet,
    so callers still call load() or convert() after this check.
    """
    try:
        image = Image.open(BytesIO(content), formats=_allowed_formats())
    except (OSError, ValueError, KeyError, Image.DecompressionBombError) as exc:
        raise InvalidImageTypeError() from exc
    if image.width * image.height > MAX_IMAGE_PIXELS:
        image.close()
        raise InvalidImageTypeError()
    return image
