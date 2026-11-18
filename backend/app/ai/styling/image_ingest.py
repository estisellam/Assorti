"""Normalize and validate garment image bytes before storage or vision."""

from __future__ import annotations

import io
from dataclasses import dataclass

from app.core.exceptions import InvalidImageTypeError

JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
RIFF_MAGIC = b"RIFF"
WEBP_MARKER = b"WEBP"
HEIC_BRANDS = {b"heic", b"heif", b"mif1", b"msf1", b"heix", b"heim"}


@dataclass(frozen=True)
class ImageIngestResult:
    content: bytes
    content_type: str
    extension: str
    vision_ready: bool


def sniff_image_format(content: bytes) -> str | None:
    """Return jpeg, png, webp, or heic when magic bytes match."""
    if len(content) < 12:
        return None
    if content.startswith(JPEG_MAGIC):
        return "jpeg"
    if content.startswith(PNG_MAGIC):
        return "png"
    if content.startswith(RIFF_MAGIC) and content[8:12] == WEBP_MARKER:
        return "webp"
    if content[4:8] == b"ftyp" and content[8:12].rstrip(b" \x00").lower() in HEIC_BRANDS:
        return "heic"
    return None


def validate_image_bytes(content: bytes) -> ImageIngestResult:
    """Validate actual image payload. HEIC is stored but not sent to vision."""
    if not content:
        raise InvalidImageTypeError()
    kind = sniff_image_format(content)
    if kind is None:
        raise InvalidImageTypeError()
    if kind == "jpeg":
        return ImageIngestResult(content, "image/jpeg", ".jpg", True)
    if kind == "png":
        return ImageIngestResult(content, "image/png", ".png", True)
    if kind == "webp":
        return ImageIngestResult(content, "image/webp", ".webp", True)
    return ImageIngestResult(content, "image/heic", ".heic", False)


def strip_jpeg_exif(content: bytes) -> bytes:
    """Remove APP1 EXIF (including GPS) from JPEG. Other formats returned unchanged."""
    if not content.startswith(JPEG_MAGIC) or len(content) < 4:
        return content
    out = io.BytesIO()
    out.write(content[:2])
    index = 2
    while index + 4 <= len(content):
        if content[index] != 0xFF:
            out.write(content[index:])
            break
        marker = content[index : index + 2]
        if marker in {b"\xff\xda"}:  # SOS — remainder is entropy-coded
            out.write(content[index:])
            break
        if marker == b"\xff\xd9":
            out.write(marker)
            break
        if marker in {b"\xff\xd8", b"\xff\x01"} or (0xD0 <= marker[1] <= 0xD7):
            out.write(marker)
            index += 2
            continue
        length = int.from_bytes(content[index + 2 : index + 4], "big")
        segment_end = index + 2 + length
        if segment_end > len(content):
            out.write(content[index:])
            break
        if marker != b"\xff\xe1":
            out.write(content[index:segment_end])
        index = segment_end
    return out.getvalue()


def cap_image_bytes(content: bytes, *, max_bytes: int = 1_500_000) -> bytes:
    """Keep original bytes when small; oversized images stay as stored display copies.

    Full VLM downscale requires Pillow (not a current dependency). We still drop
    EXIF and avoid sending HEIC to vision.
    """
    if len(content) <= max_bytes:
        return content
    return content
