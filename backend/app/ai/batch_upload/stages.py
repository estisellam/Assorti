"""Stage implementations. Ollama detects; Pillow segments and removes the background.

A cloud provider can replace any stage in phase 4 without changing the pipeline.
rembg supplies the mask when background removal is enabled and the model loads.
Otherwise a flat-background mask is used, which is enough for clothes on a plain
surface and for the synthetic tests.
"""

from __future__ import annotations

import io
import json
import statistics
from typing import Any

import httpx
from PIL import Image, ImageOps

from app.ai.batch_upload.types import Box, Detection
from app.utils.image_guard import open_upload_image

MAX_ITEMS = 10
SHOE_LABELS = {"shoe", "shoes", "sneaker", "sneakers", "boot", "boots", "sandal", "sandals", "heel", "heels", "loafer", "loafers"}
ACCESSORY_LABELS = {"belt", "jewellery", "jewelry", "necklace", "earring", "earrings", "bracelet", "ring", "watch", "sunglasses", "scarf"}
MIN_AREA = 0.015
MIN_ACCESSORY_AREA = 0.004

FRIENDLY = {
    "none_detected": "We couldn't find separate garments in that photo. You can add it as one piece instead.",
    "detection_failed": "We couldn't separate the garments in that photo. You can add it as one piece instead.",
    "person_in_photo": "This works for clothes laid flat, not for a photo of a person. Add one piece instead.",
}

_DETECT_PROMPT = (
    "You see one photo of garments laid on a surface. Return minified JSON only, no markdown.\n"
    '{"contains_person": false, "items": [{"label": "shirt", "box": [x, y, width, height]}]}\n'
    "box values are fractions of the image from 0 to 1, origin top-left.\n"
    "A pair of shoes is one item, not two.\n"
    "Include belts, jewellery, and other small accessories when they are clearly separate.\n"
    "Give overlapping garments separate boxes when both are visible.\n"
    "If a person is wearing the clothes or standing in the photo, set contains_person true and items to [].\n"
    "At most 10 items."
)


def strip_metadata(content: bytes) -> bytes:
    """Re-encode so EXIF, including GPS, is not stored."""
    with open_upload_image(content) as image:
        clean = ImageOps.exif_transpose(image).convert("RGB")
        buffer = io.BytesIO()
        clean.save(buffer, format="PNG")
        return buffer.getvalue()


def normalize_box(raw: Any) -> Box | None:
    if isinstance(raw, dict):
        label = str(raw.get("label") or "")
        values = raw.get("box") or raw.get("bbox")
    elif isinstance(raw, (list, tuple)) and len(raw) >= 4:
        label = ""
        values = raw
    else:
        return None
    if not isinstance(values, (list, tuple)) or len(values) < 4:
        return None
    try:
        x, y, width, height = (float(values[0]), float(values[1]), float(values[2]), float(values[3]))
    except (TypeError, ValueError):
        return None
    scale = 1.0
    largest = max(abs(x), abs(y), abs(width), abs(height), abs(x + width), abs(y + height))
    if largest > 1.5:
        scale = 1000.0 if largest > 100 else 100.0
    x, y, width, height = x / scale, y / scale, width / scale, height / scale
    if width <= 0 or height <= 0:
        return None
    x = min(max(x, 0.0), 1.0)
    y = min(max(y, 0.0), 1.0)
    width = min(width, 1.0 - x)
    height = min(height, 1.0 - y)
    if width <= 0.01 or height <= 0.01:
        return None
    return Box(x=x, y=y, width=width, height=height, label=label.strip().lower())


def _iou(a: Box, b: Box) -> float:
    ax2, ay2 = a.x + a.width, a.y + a.height
    bx2, by2 = b.x + b.width, b.y + b.height
    ix1, iy1 = max(a.x, b.x), max(a.y, b.y)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = a.width * a.height + b.width * b.height - inter
    return inter / union if union else 0.0


def _union(a: Box, b: Box) -> Box:
    x1, y1 = min(a.x, b.x), min(a.y, b.y)
    x2, y2 = max(a.x + a.width, b.x + b.width), max(a.y + a.height, b.y + b.height)
    return Box(x=x1, y=y1, width=x2 - x1, height=y2 - y1, label="shoes")


def prepare_boxes(boxes: list[Box]) -> list[Box]:
    """Drop specks, merge a shoe pair, drop near-duplicates, and cap at 10."""
    kept: list[Box] = []
    for box in boxes:
        area = box.width * box.height
        floor = MIN_ACCESSORY_AREA if box.label in ACCESSORY_LABELS else MIN_AREA
        if area >= floor:
            kept.append(box)
    shoes = [box for box in kept if box.label in SHOE_LABELS]
    others = [box for box in kept if box.label not in SHOE_LABELS]
    merged: list[Box] = []
    used: set[int] = set()
    for index, box in enumerate(shoes):
        if index in used:
            continue
        current = box
        for other_index, other in enumerate(shoes[index + 1 :], start=index + 1):
            if other_index in used:
                continue
            close = abs((box.x + box.width / 2) - (other.x + other.width / 2)) < 0.28
            close = close and abs((box.y + box.height / 2) - (other.y + other.height / 2)) < 0.28
            if close or _iou(current, other) > 0.05:
                current = _union(current, other)
                used.add(other_index)
        merged.append(current)
    ordered = sorted(others + merged, key=lambda box: box.width * box.height, reverse=True)
    unique: list[Box] = []
    for box in ordered:
        if any(_iou(box, kept_box) > 0.8 for kept_box in unique):
            continue
        unique.append(box)
        if len(unique) == MAX_ITEMS:
            break
    return unique


def crop_box(image: Image.Image, box: Box) -> Image.Image:
    width, height = image.size
    left = int(box.x * width)
    top = int(box.y * height)
    right = max(left + 1, int((box.x + box.width) * width))
    bottom = max(top + 1, int((box.y + box.height) * height))
    return image.crop((left, top, min(right, width), min(bottom, height)))


def png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class FlatBackgroundSegmenter:
    """Mask pixels that differ from the corner colour. Works on a plain surface."""

    def segment(self, crop: Image.Image) -> Image.Image:
        rgb = crop.convert("RGB")
        width, height = rgb.size
        if width == 0 or height == 0:
            return Image.new("L", rgb.size, 0)
        pixels = rgb.load()
        corners = [
            pixels[0, 0],
            pixels[width - 1, 0],
            pixels[0, height - 1],
            pixels[width - 1, height - 1],
        ]
        background = tuple(int(statistics.median(channel)) for channel in zip(*corners))
        mask = Image.new("L", rgb.size, 0)
        mask_pixels = mask.load()
        for y in range(height):
            for x in range(width):
                red, green, blue = pixels[x, y]
                distance = abs(red - background[0]) + abs(green - background[1]) + abs(blue - background[2])
                mask_pixels[x, y] = 255 if distance > 60 else 0
        return mask


class RembgSegmenter:
    """Mask from local rembg, with the flat-colour mask as a fallback."""

    def __init__(self, fallback: FlatBackgroundSegmenter | None = None) -> None:
        self._fallback = fallback or FlatBackgroundSegmenter()

    def segment(self, crop: Image.Image) -> Image.Image:
        from app.ai.styling.background_removal import background_removal_enabled, cut_out

        if background_removal_enabled():
            outcome = cut_out(crop)
            if outcome.image is not None:
                return outcome.image.getchannel("A")
        return self._fallback.segment(crop)


class MaskBackgroundRemover:
    def remove_background(self, crop: Image.Image, mask: Image.Image) -> Image.Image:
        rgba = crop.convert("RGBA")
        rgba.putalpha(mask.convert("L").resize(rgba.size))
        return rgba


class OllamaGarmentDetector:
    """Ask the installed vision model for JSON bounding boxes."""

    def __init__(self, *, base_url: str, model: str, timeout_seconds: float = 45.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout_seconds

    def detect(self, image: Image.Image) -> Detection:
        import base64

        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="JPEG", quality=85)
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        payload = {
            "model": self._model,
            "messages": [{"role": "user", "content": _DETECT_PROMPT, "images": [encoded]}],
            "format": "json",
            "stream": False,
            "options": {"temperature": 0.1},
        }
        try:
            response = httpx.post(
                f"{self._base_url}/api/chat",
                json=payload,
                timeout=self._timeout,
            )
            response.raise_for_status()
            content = response.json().get("message", {}).get("content", "{}")
            parsed = json.loads(content)
        except (httpx.HTTPError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise RuntimeError("detection_failed") from exc
        contains_person = bool(parsed.get("contains_person"))
        items = [box for raw in parsed.get("items") or [] if (box := normalize_box(raw))]
        return Detection(items=items, contains_person=contains_person)


class AnalyzerTagger:
    def __init__(self, analyzer: Any) -> None:
        self._analyzer = analyzer

    def tag(self, image_bytes: bytes) -> dict:
        metadata = self._analyzer.analyze_image_bytes(image_bytes)
        if hasattr(metadata, "model_dump"):
            return metadata.model_dump(mode="json")
        return dict(metadata)
