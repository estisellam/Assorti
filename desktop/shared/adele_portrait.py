"""Shared Adèle portrait assets and face-centered cropping."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPixmap

IMAGES_DIR = Path(__file__).resolve().parents[1] / "resources" / "images"
SOURCE_PATH = IMAGES_DIR / "adele.png"
ASSETS_DIR = IMAGES_DIR / "adele"

# Face focal point in normalized source coordinates (1254×1254 headshot).
FOCAL_X = 0.50
FOCAL_Y = 0.40
CROP_COVERAGE = 0.92

PORTRAIT_VARIANTS: dict[str, int] = {
    "xs": 104,  # 52pt @2x
    "sm": 112,  # 56pt @2x
    "md": 160,  # 80pt @2x
    "lg": 208,  # 104pt @2x
}

DISPLAY_SIZE_TO_VARIANT: dict[int, str] = {
    52: "xs",
    56: "sm",
    80: "md",
    104: "lg",
}


@dataclass(frozen=True)
class PortraitCrop:
    """Square crop region in source-image coordinates."""

    left: int
    top: int
    side: int


_cache: dict[tuple[str, int], QPixmap | None] = {}
_source_mtime_ns: int | None = None


def portrait_asset_path(variant: str) -> Path:
    """Return the on-disk path for a portrait variant."""
    return ASSETS_DIR / f"avatar-{variant}.png"


def portrait_crop(source: QPixmap) -> PortraitCrop:
    """Compute a face-centered square crop for Adèle's headshot."""
    width = source.width()
    height = source.height()
    side = max(1, int(min(width, height) * CROP_COVERAGE))
    center_x = int(width * FOCAL_X)
    center_y = int(height * FOCAL_Y)
    left = max(0, min(center_x - side // 2, width - side))
    top = max(0, min(center_y - side // 2, height - side))
    return PortraitCrop(left=left, top=top, side=side)


def render_portrait_pixmap(source: QPixmap, *, pixel_size: int) -> QPixmap:
    """Crop around the face and scale to an exact square without distortion."""
    crop = portrait_crop(source)
    cropped = source.copy(QRect(crop.left, crop.top, crop.side, crop.side))
    return cropped.scaled(
        pixel_size,
        pixel_size,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def _source_pixmap() -> QPixmap | None:
    if not SOURCE_PATH.exists():
        return None
    pixmap = QPixmap(str(SOURCE_PATH))
    return pixmap if not pixmap.isNull() else None


def _invalidate_if_source_changed() -> None:
    global _source_mtime_ns
    if not SOURCE_PATH.exists():
        _cache.clear()
        _source_mtime_ns = None
        return
    mtime_ns = SOURCE_PATH.stat().st_mtime_ns
    if _source_mtime_ns != mtime_ns:
        _cache.clear()
        _source_mtime_ns = mtime_ns


def portrait_pixmap_for_display(display_size: int) -> QPixmap | None:
    """Return a sharp portrait pixmap for a UI display size."""
    _invalidate_if_source_changed()
    variant = DISPLAY_SIZE_TO_VARIANT.get(display_size)
    if variant is None:
        closest = min(DISPLAY_SIZE_TO_VARIANT, key=lambda size: abs(size - display_size))
        variant = DISPLAY_SIZE_TO_VARIANT[closest]
        asset_px = int(display_size * 2)
    else:
        asset_px = PORTRAIT_VARIANTS[variant]

    cache_key = (variant, display_size)
    if cache_key in _cache:
        return _cache[cache_key]

    asset_path = portrait_asset_path(variant)
    pixmap: QPixmap | None = None
    if asset_path.exists():
        loaded = QPixmap(str(asset_path))
        if not loaded.isNull():
            pixmap = loaded.scaled(
                display_size,
                display_size,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

    if pixmap is None or pixmap.isNull():
        source = _source_pixmap()
        if source is None:
            _cache[cache_key] = None
            return None
        rendered = render_portrait_pixmap(source, pixel_size=asset_px)
        pixmap = rendered.scaled(
            display_size,
            display_size,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    _cache[cache_key] = pixmap
    return pixmap


def clear_portrait_cache() -> None:
    """Clear cached portrait pixmaps (e.g. after replacing the source image)."""
    global _source_mtime_ns
    _cache.clear()
    _source_mtime_ns = None


__all__ = [
    "ASSETS_DIR",
    "CROP_COVERAGE",
    "DISPLAY_SIZE_TO_VARIANT",
    "FOCAL_X",
    "FOCAL_Y",
    "IMAGES_DIR",
    "PORTRAIT_VARIANTS",
    "SOURCE_PATH",
    "clear_portrait_cache",
    "portrait_asset_path",
    "portrait_crop",
    "portrait_pixmap_for_display",
    "render_portrait_pixmap",
]
