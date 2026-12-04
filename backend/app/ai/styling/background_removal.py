"""Local background removal for garment photos.

Cloth segmentation runs first so sleeves and hems stay attached. Stripes the
cloth model clips are filled back when their color belongs to the garment.
A general
salient-object model is the fallback when the cloth mask is empty or has a
hole, which happens for shoes and other non-cloth items. Photos stay on this
machine. When both models are missing, callers keep the original photo.
"""

from __future__ import annotations

import io
import logging
import threading
import time
from dataclasses import dataclass

import numpy as np
from app.config.settings import settings
from PIL import Image, ImageChops

logger = logging.getLogger(__name__)

_MIN_OPAQUE_FRACTION = 0.015
_MAX_OPAQUE_FRACTION = 0.97
# A cloth mask covering less than this share of the photo is usually a partial
# cut (a sleeve or a hem), so the general model gets a turn.
_MIN_CLOTH_OPAQUE_FRACTION = 0.12
# A heel-sized hole means the cloth model latched onto the wrong region.
_MAX_HOLE_OF_FOREGROUND = 0.04
_CLOTH_MODEL = "u2net_cloth_seg"
# Radii are for a 1600px-long photo and scale down with the image.
_RESTORE_DISPLAY_EDGE = 1600
_RESTORE_GROW = 20
_RESTORE_CLOSE = 16
_RESTORE_FAR = 80
# Stop when color growth leaves the garment and starts eating the background.
_MAX_COLOR_GROWTH = 0.05
_LINE_MIN_SIDE = 14
_LINE_ASPECT = 4

_lock = threading.Lock()
_session: object | None = None
_session_failed = False
_cloth_session: object | None = None
_cloth_session_failed = False


@dataclass(frozen=True)
class RemovalOutcome:
    """Cut-out image, or a reason the original photo should be kept."""

    image: Image.Image | None
    reason: str


def background_removal_enabled() -> bool:
    """Return True when garment uploads should store a transparent cut-out."""
    return bool(settings.remove_background)


def cut_out(image: Image.Image, *, enabled: bool | None = None) -> RemovalOutcome:
    """Return an RGBA cut-out.

    `reason` is removed, disabled, unavailable, failed, or poor_mask.
    """
    active = background_removal_enabled() if enabled is None else enabled
    if not active:
        return RemovalOutcome(image=None, reason="disabled")
    started = time.perf_counter()
    cloth = _cloth_cutout(image)
    if cloth is not None:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        logger.info(
            "[garment-image] background_removal=removed source=cloth "
            "opaque_fraction=%.3f ms=%s",
            _opaque_fraction(cloth),
            elapsed_ms,
        )
        return RemovalOutcome(image=cloth, reason="removed")
    session = _get_session()
    if session is None:
        return RemovalOutcome(image=None, reason="unavailable")
    try:
        from rembg import remove

        with _lock:
            result = remove(image, session=session)
    except Exception:
        logger.exception("[garment-image] background_removal_failed")
        return RemovalOutcome(image=None, reason="failed")
    rgba = _as_rgba(result)
    if rgba is None:
        logger.error(
            "[garment-image] background_removal_failed reason=unreadable_result"
        )
        return RemovalOutcome(image=None, reason="failed")
    fraction = _opaque_fraction(rgba)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if not _MIN_OPAQUE_FRACTION <= fraction <= _MAX_OPAQUE_FRACTION:
        logger.info(
            "[garment-image] background_removal=poor_mask opaque_fraction=%.3f ms=%s",
            fraction,
            elapsed_ms,
        )
        return RemovalOutcome(image=None, reason="poor_mask")
    logger.info(
        "[garment-image] background_removal=removed source=general "
        "opaque_fraction=%.3f ms=%s model=%s",
        fraction,
        elapsed_ms,
        _model_name(),
    )
    return RemovalOutcome(image=rgba, reason="removed")


def _model_name() -> str:
    return (settings.remove_background_model or "u2netp").strip() or "u2netp"


def _get_session() -> object | None:
    global _session, _session_failed
    if _session_failed:
        return None
    if _session is not None:
        return _session
    with _lock:
        if _session is not None or _session_failed:
            return _session
        model = _model_name()
        try:
            from rembg import new_session

            logger.info("[garment-image] loading_background_model=%s", model)
            _session = new_session(model)
        except Exception:
            logger.exception(
                "[garment-image] background_model_unavailable model=%s",
                model,
            )
            _session_failed = True
            return None
        return _session


def _as_rgba(result: object) -> Image.Image | None:
    if isinstance(result, Image.Image):
        return result.convert("RGBA")
    if isinstance(result, (bytes, bytearray)):
        try:
            with Image.open(io.BytesIO(result)) as decoded:
                return decoded.convert("RGBA")
        except Exception:
            logger.exception("[garment-image] background_removal_failed")
            return None
    return None


def _opaque_fraction(image: Image.Image) -> float:
    width, height = image.size
    total = width * height
    if total <= 0:
        return 0.0
    histogram = image.getchannel("A").histogram()
    opaque = sum(histogram[32:])
    return opaque / total


def _get_cloth_session() -> object | None:
    global _cloth_session, _cloth_session_failed
    if _cloth_session_failed:
        return None
    if _cloth_session is not None:
        return _cloth_session
    with _lock:
        if _cloth_session is not None or _cloth_session_failed:
            return _cloth_session
        try:
            from rembg import new_session

            logger.info("[garment-image] loading_background_model=%s", _CLOTH_MODEL)
            _cloth_session = new_session(_CLOTH_MODEL)
        except Exception:
            logger.exception(
                "[garment-image] background_model_unavailable model=%s",
                _CLOTH_MODEL,
            )
            _cloth_session_failed = True
            return None
        return _cloth_session


def _cloth_cutout(image: Image.Image) -> Image.Image | None:
    """Segment upper, lower, and full garments into one mask. None if unusable."""
    session = _get_cloth_session()
    if session is None:
        return None
    try:
        with _lock:
            masks = session.predict(image.convert("RGB"))  # type: ignore[attr-defined]
    except Exception:
        logger.exception("[garment-image] background_removal_failed")
        return None
    mask = _combine_cloth_masks(list(masks), image.size)
    if not _cloth_mask_is_usable(mask):
        return None
    mask = _restore_clipped_colors(image, mask)
    rgba = image.convert("RGBA")
    rgba.putalpha(mask)
    return rgba


def _combine_cloth_masks(
    masks: list[Image.Image], size: tuple[int, int]
) -> Image.Image:
    """Union every cloth class so a dress and a shirt both survive."""
    union = Image.new("L", size, 0)
    for mask in masks:
        gray = mask.convert("L")
        if gray.size != size:
            gray = gray.resize(size, Image.Resampling.NEAREST)
        union = ImageChops.lighter(union, gray)
    return union.point(lambda value: 255 if value >= 128 else 0)


def _cloth_mask_is_usable(mask: Image.Image) -> bool:
    coverage = _mask_coverage(mask)
    if not _MIN_CLOTH_OPAQUE_FRACTION <= coverage <= _MAX_OPAQUE_FRACTION:
        logger.info(
            "[garment-image] cloth_mask=rejected opaque_fraction=%.3f",
            coverage,
        )
        return False
    hole_ratio = _interior_hole_ratio(mask)
    if hole_ratio > _MAX_HOLE_OF_FOREGROUND:
        logger.info("[garment-image] cloth_mask=rejected hole_ratio=%.3f", hole_ratio)
        return False
    return True


def _mask_coverage(mask: Image.Image) -> float:
    width, height = mask.size
    total = width * height
    if total <= 0:
        return 0.0
    histogram = mask.histogram()
    return sum(histogram[128:]) / total


def _interior_hole_ratio(mask: Image.Image) -> float:
    """Area of enclosed transparent holes divided by the foreground area."""
    width, height = mask.size
    total = width * height
    if total <= 0:
        return 0.0
    raw = mask.tobytes()
    foreground = sum(1 for value in raw if value >= 128)
    if foreground <= 0:
        return 1.0
    seen = bytearray(total)
    stack: list[int] = []

    def push(index: int) -> None:
        if seen[index] or raw[index] >= 128:
            return
        seen[index] = 1
        stack.append(index)

    for x in range(width):
        push(x)
        push((height - 1) * width + x)
    for y in range(height):
        push(y * width)
        push(y * width + width - 1)
    while stack:
        index = stack.pop()
        x = index % width
        y = index // width
        if x > 0:
            push(index - 1)
        if x + 1 < width:
            push(index + 1)
        if y > 0:
            push(index - width)
        if y + 1 < height:
            push(index + width)
    holes = sum(1 for index, value in enumerate(raw) if value < 128 and not seen[index])
    return holes / foreground


def _scaled_radius(long_edge: int, at_display: int) -> int:
    return max(3, round(at_display * long_edge / _RESTORE_DISPLAY_EDGE))


def _dilate_square(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return mask
    window = 2 * radius + 1
    padded = np.pad(mask.astype(np.uint32), radius)
    summed = np.pad(padded, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    height, width = mask.shape
    total = (
        summed[window : window + height, window : window + width]
        - summed[0:height, window : window + width]
        - summed[window : window + height, 0:width]
        + summed[0:height, 0:width]
    )
    return total > 0


def _erode_square(mask: np.ndarray, radius: int) -> np.ndarray:
    return ~_dilate_square(~mask, radius)


def _color_share(pixels: np.ndarray) -> np.ndarray:
    quantized = pixels.astype(np.uint16).reshape(-1, 3) // 16
    index = quantized[:, 0] * 256 + quantized[:, 1] * 16 + quantized[:, 2]
    counts = np.bincount(index, minlength=4096).astype(np.float64)
    total = float(counts.sum())
    if total <= 0:
        return np.zeros(4096, dtype=np.float64)
    return counts / total


def _garment_only_colors(
    rgb: np.ndarray, mask: np.ndarray, far: int
) -> np.ndarray:
    """True where a color is common on the garment and rare on the floor."""
    background = ~_dilate_square(mask, far)
    if int(background.sum()) < 100:
        return np.zeros(mask.shape, dtype=bool)
    foreground_share = _color_share(rgb[mask])
    background_share = _color_share(rgb[background])
    quantized = rgb.astype(np.uint16) // 16
    index = quantized[:, :, 0] * 256 + quantized[:, :, 1] * 16 + quantized[:, :, 2]
    foreground = foreground_share[index]
    return (foreground > 0.003) & (foreground > background_share[index] * 15)


def _restore_clipped_colors(image: Image.Image, mask: Image.Image) -> Image.Image:
    """Fill gaps whose color belongs to the garment and not to the background.

    White stripes on a light floor are invisible to the cloth model. Colors that
    are common on the kept garment and rare on the surrounding floor are grown
    back across those stripes. A result that spreads too far is discarded.
    """
    rgb = np.asarray(image.convert("RGB"))
    kept = np.asarray(mask) >= 128
    if int(kept.sum()) < 100 or int((~kept).sum()) < 100:
        return mask
    long_edge = max(kept.shape)
    grow = _scaled_radius(long_edge, _RESTORE_GROW)
    close = _scaled_radius(long_edge, _RESTORE_CLOSE)
    colors = _garment_only_colors(rgb, kept, _scaled_radius(long_edge, _RESTORE_FAR))
    grown = kept
    limit = _MAX_COLOR_GROWTH * float(kept.sum())
    for _ in range(40):
        nxt = grown | (colors & _dilate_square(grown, grow))
        if int(nxt.sum()) == int(grown.sum()):
            grown = nxt
            break
        if float(nxt.sum() - kept.sum()) > limit:
            return mask
        grown = nxt
    closed = _erode_square(_dilate_square(grown, close), close)
    restored = _drop_thin_additions(kept, closed)
    return Image.fromarray(np.where(restored, np.uint8(255), np.uint8(0)))


def _drop_thin_additions(original: np.ndarray, updated: np.ndarray) -> np.ndarray:
    """Remove restored streaks, such as a cord, and keep filled fabric."""
    added = updated & ~original
    height, width = added.shape
    seen = np.zeros(height * width, dtype=bool)
    flat = added.ravel().copy()
    for start in np.flatnonzero(added):
        if seen[start]:
            continue
        stack = [int(start)]
        seen[start] = True
        pixels = [int(start)]
        while stack:
            current = stack.pop()
            y, x = divmod(current, width)
            for nxt in (
                current - 1,
                current + 1,
                current - width,
                current + width,
            ):
                if nxt < 0 or nxt >= height * width or seen[nxt] or not flat[nxt]:
                    continue
                ny, nx = divmod(nxt, width)
                if abs(ny - y) + abs(nx - x) != 1:
                    continue
                seen[nxt] = True
                stack.append(nxt)
                pixels.append(nxt)
        ys = [pixel // width for pixel in pixels]
        xs = [pixel % width for pixel in pixels]
        short = min(max(ys) - min(ys), max(xs) - min(xs)) + 1
        long = max(max(ys) - min(ys), max(xs) - min(xs)) + 1
        if short <= _LINE_MIN_SIDE and long >= short * _LINE_ASPECT:
            for pixel in pixels:
                flat[pixel] = False
    return original | flat.reshape(added.shape)
