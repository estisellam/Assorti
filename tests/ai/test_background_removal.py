"""Background removal runs before the wardrobe image is stored."""

import sys
from io import BytesIO
from types import ModuleType

from PIL import Image

from app.ai.batch_upload.stages import RembgSegmenter
from app.ai.styling import background_removal as removal
from app.ai.styling.background_removal import RemovalOutcome
from app.ai.styling.image_processor import normalize_garment_images
from app.config.settings import settings


def _png(size: tuple[int, int] = (64, 64), color: tuple[int, int, int] = (240, 240, 240)) -> bytes:
    image = Image.new("RGB", size, color)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _opaque_center(image: Image.Image) -> Image.Image:
    rgba = Image.new("RGBA", image.size, (0, 0, 0, 0))
    pixels = rgba.load()
    width, height = image.size
    for y in range(height // 4, 3 * height // 4):
        for x in range(width // 4, 3 * width // 4):
            pixels[x, y] = (180, 30, 30, 255)
    return rgba


def test_cut_out_keeps_a_usable_mask(monkeypatch) -> None:
    monkeypatch.setattr(settings, "remove_background", True)
    monkeypatch.setattr(removal, "_session", object())
    monkeypatch.setattr(removal, "_session_failed", False)
    monkeypatch.setattr(removal, "_get_cloth_session", lambda: None)
    fake = ModuleType("rembg")
    fake.remove = lambda data, session=None, **kwargs: _opaque_center(data)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "rembg", fake)

    outcome = removal.cut_out(Image.new("RGB", (40, 40), "white"), enabled=True)

    assert outcome.reason == "removed"
    assert outcome.image is not None
    assert outcome.image.mode == "RGBA"
    assert outcome.image.getpixel((0, 0))[3] == 0
    assert outcome.image.getpixel((20, 20))[3] == 255


def test_cut_out_prefers_a_solid_cloth_mask(monkeypatch) -> None:
    monkeypatch.setattr(settings, "remove_background", True)

    class _Cloth:
        def predict(self, image: Image.Image) -> list[Image.Image]:
            mask = Image.new("L", image.size, 0)
            for y in range(10, 30):
                for x in range(10, 30):
                    mask.putpixel((x, y), 255)
            return [mask]

    monkeypatch.setattr(removal, "_get_cloth_session", lambda: _Cloth())

    outcome = removal.cut_out(Image.new("RGB", (40, 40), "white"), enabled=True)

    assert outcome.reason == "removed"
    assert outcome.image is not None
    assert outcome.image.getpixel((20, 20))[3] == 255
    assert outcome.image.getpixel((0, 0))[3] == 0


def test_cut_out_falls_back_when_the_cloth_mask_has_a_hole(monkeypatch) -> None:
    monkeypatch.setattr(settings, "remove_background", True)
    monkeypatch.setattr(removal, "_session", object())
    monkeypatch.setattr(removal, "_session_failed", False)

    class _Cloth:
        def predict(self, image: Image.Image) -> list[Image.Image]:
            mask = Image.new("L", image.size, 0)
            for y in range(4, 36):
                for x in range(4, 36):
                    if not (14 <= x < 26 and 14 <= y < 26):
                        mask.putpixel((x, y), 255)
            return [mask]

    monkeypatch.setattr(removal, "_get_cloth_session", lambda: _Cloth())
    fake = ModuleType("rembg")
    fake.remove = lambda data, session=None, **kwargs: _opaque_center(data)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "rembg", fake)

    outcome = removal.cut_out(Image.new("RGB", (40, 40), "white"), enabled=True)

    assert outcome.reason == "removed"
    assert outcome.image is not None
    assert outcome.image.getpixel((20, 20))[3] == 255
    assert outcome.image.getpixel((5, 5))[3] == 0


def test_cut_out_falls_back_when_the_cloth_mask_is_only_a_partial_cut(monkeypatch) -> None:
    monkeypatch.setattr(settings, "remove_background", True)
    monkeypatch.setattr(removal, "_session", object())
    monkeypatch.setattr(removal, "_session_failed", False)

    class _Cloth:
        def predict(self, image: Image.Image) -> list[Image.Image]:
            mask = Image.new("L", image.size, 0)
            for y in range(10, 14):
                for x in range(10, 20):
                    mask.putpixel((x, y), 255)
            return [mask]

    monkeypatch.setattr(removal, "_get_cloth_session", lambda: _Cloth())
    fake = ModuleType("rembg")
    fake.remove = lambda data, session=None, **kwargs: _opaque_center(data)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "rembg", fake)

    outcome = removal.cut_out(Image.new("RGB", (40, 40), "white"), enabled=True)

    assert outcome.reason == "removed"
    assert outcome.image is not None
    assert outcome.image.getpixel((20, 20))[3] == 255


def test_cut_out_rejects_an_empty_mask(monkeypatch) -> None:
    monkeypatch.setattr(settings, "remove_background", True)
    monkeypatch.setattr(removal, "_session", object())
    monkeypatch.setattr(removal, "_session_failed", False)
    monkeypatch.setattr(removal, "_get_cloth_session", lambda: None)
    fake = ModuleType("rembg")
    fake.remove = lambda data, session=None, **kwargs: Image.new(  # type: ignore[attr-defined]
        "RGBA", data.size, (0, 0, 0, 0)
    )
    monkeypatch.setitem(sys.modules, "rembg", fake)

    outcome = removal.cut_out(Image.new("RGB", (32, 32), "white"), enabled=True)

    assert outcome.reason == "poor_mask"
    assert outcome.image is None


def test_display_image_is_a_transparent_png(monkeypatch) -> None:
    monkeypatch.setattr(settings, "remove_background", False)

    def fake(image: Image.Image, enabled: bool = True) -> RemovalOutcome:
        return RemovalOutcome(_opaque_center(image), "removed")

    monkeypatch.setattr("app.ai.styling.image_processor.cut_out", fake)
    result = normalize_garment_images(_png(), remove_background=True)
    display = Image.open(BytesIO(result.display))
    thumb = Image.open(BytesIO(result.thumbnail))

    assert result.content_type == "image/png"
    assert result.extension == ".png"
    assert result.vision.startswith(b"\xff\xd8\xff")
    assert display.mode == "RGBA"
    assert display.getpixel((0, 0))[3] == 0
    assert display.getpixel((32, 32))[3] == 255
    assert thumb.mode == "RGBA"


def test_poor_mask_falls_back_to_the_tile_crop(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.ai.styling.image_processor.cut_out",
        lambda image, enabled=True: RemovalOutcome(None, "poor_mask"),
    )

    result = normalize_garment_images(_png((400, 100)), remove_background=True)
    display = Image.open(BytesIO(result.display))

    assert result.content_type == "image/jpeg"
    assert abs((display.size[0] / display.size[1]) - 0.75) < 0.05


def test_unavailable_model_keeps_the_full_frame(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.ai.styling.image_processor.cut_out",
        lambda image, enabled=True: RemovalOutcome(None, "unavailable"),
    )

    result = normalize_garment_images(_png((200, 50)), remove_background=True)
    display = Image.open(BytesIO(result.display))

    assert result.content_type == "image/jpeg"
    assert display.size == (200, 50)


def test_disabled_removal_does_not_call_rembg(monkeypatch) -> None:
    monkeypatch.setattr(settings, "remove_background", False)
    calls: list[object] = []
    monkeypatch.setattr(
        "app.ai.styling.image_processor.cut_out",
        lambda image, enabled=True: calls.append(image),
    )

    result = normalize_garment_images(_png((32, 32)))

    assert calls == []
    assert result.content_type == "image/jpeg"
    assert result.extension == ".jpg"


def test_batch_segmenter_uses_rembg_and_falls_back(monkeypatch) -> None:
    monkeypatch.setattr(settings, "remove_background", True)

    def fake(image: Image.Image, enabled: bool | None = None) -> RemovalOutcome:
        return RemovalOutcome(_opaque_center(image), "removed")

    monkeypatch.setattr("app.ai.styling.background_removal.cut_out", fake)
    mask = RembgSegmenter().segment(Image.new("RGB", (40, 40), "white"))
    assert mask.mode == "L"
    assert mask.getpixel((0, 0)) == 0
    assert mask.getpixel((20, 20)) == 255

    monkeypatch.setattr(
        "app.ai.styling.background_removal.cut_out",
        lambda image, enabled=None: RemovalOutcome(None, "unavailable"),
    )
    crop = Image.new("RGB", (20, 20), "white")
    for x in range(8, 12):
        for y in range(8, 12):
            crop.putpixel((x, y), (0, 0, 0))
    fallback = RembgSegmenter().segment(crop)
    assert fallback.getpixel((0, 0)) == 0
    assert fallback.getpixel((10, 10)) == 255


def test_restore_fills_a_clipped_stripe_and_leaves_the_floor() -> None:
    width, height = 180, 80
    image = Image.new("RGB", (width, height), (240, 240, 236))
    for y in range(20, 60):
        for x in range(15, 160):
            color = (150, 40, 55) if (y // 4) % 2 == 0 else (40, 48, 90)
            image.putpixel((x, y), color)
    for y in range(5, 75):
        image.putpixel((170, y), (20, 20, 20))
        image.putpixel((171, y), (20, 20, 20))
    mask = Image.new("L", (width, height), 0)
    for y in range(20, 60):
        for x in range(15, 160):
            if not (80 <= x < 96 and 30 <= y < 46):
                mask.putpixel((x, y), 255)

    restored = removal._restore_clipped_colors(image, mask)

    assert restored.getpixel((88, 38)) == 255
    assert restored.getpixel((5, 5)) == 0
    assert restored.getpixel((170, 40)) == 0
